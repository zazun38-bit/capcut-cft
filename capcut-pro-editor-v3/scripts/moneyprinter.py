"""Optional MoneyPrinterTurbo API client. Never starts paid jobs implicitly.

API contract checked against harry0703/MoneyPrinterTurbo on 2026-12-14:
POST /api/v1/scripts, /audio, /videos; GET /api/v1/tasks/{id}; x-api-key.
Requires a separately configured MoneyPrinterTurbo service. No bundled backend.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("API redirect bị từ chối. Cấu hình base URL đúng; không chuyển API key qua host khác.")


class MoneyPrinter:
    def __init__(self, base_url="http://127.0.0.1:8080", api_key=None, timeout=120):
        parsed = urlsplit(base_url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Base URL phải là HTTP(S), không kèm credentials/query/fragment.")
        if parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Dùng HTTPS cho MoneyPrinterTurbo ngoài localhost.")
        self.base = base_url.rstrip("/") + "/"
        self.origin = (parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        self.key, self.timeout = api_key, timeout
        self.opener = build_opener(NoRedirect())

    def resolve(self, path):
        url = urljoin(self.base, path)
        parsed = urlsplit(url)
        origin = (parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        if origin != self.origin or parsed.username or parsed.password or parsed.fragment:
            raise ValueError("Chỉ tải kết quả từ cùng origin với MoneyPrinterTurbo.")
        return url

    def open(self, path, payload=None):
        headers = {"Accept": "application/json"}
        if self.key:
            headers["x-api-key"] = self.key
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(self.resolve(path), data=data, headers=headers)
        try:
            return self.opener.open(request, timeout=self.timeout)
        except HTTPError as exc:
            raise RuntimeError(f"MoneyPrinterTurbo HTTP {exc.code}; kiểm tra URL, API key và cấu hình service.") from exc
        except URLError as exc:
            raise RuntimeError("Không kết nối được MoneyPrinterTurbo. Khởi động service riêng trước.") from exc

    def call(self, path, payload=None):
        with self.open(path, payload) as response:
            raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise RuntimeError("API JSON quá lớn.")
        value = json.loads(raw)
        if not isinstance(value, dict) or value.get("status") != 200 or not isinstance(value.get("data"), dict):
            raise RuntimeError("MoneyPrinterTurbo trả response lỗi/không đúng schema.")
        return value["data"]

    def submit(self, payload, kind="videos"):
        if kind not in ("audio", "videos"):
            raise ValueError("kind phải là audio hoặc videos")
        result = self.call(f"api/v1/{kind}", payload)
        if not isinstance(result.get("task_id"), str) or not result["task_id"]:
            raise RuntimeError("API không trả task_id.")
        return result

    def status(self, task_id):
        if not isinstance(task_id, str) or not task_id or len(task_id) > 128:
            raise ValueError("task_id không hợp lệ.")
        return self.call("api/v1/tasks/" + quote(task_id, safe=""))

    def wait(self, task_id, timeout=900, interval=3):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            result = self.status(task_id)
            if result.get("state") == 1:
                return result
            if result.get("state") == -1:
                raise RuntimeError("MoneyPrinterTurbo task thất bại. Xem log service bằng task_id.")
            time.sleep(min(interval, max(0, deadline - time.monotonic())))
        raise TimeoutError(f"Task chưa xong sau {timeout}s. Dùng lệnh status/fetch, không submit lại.")

    def download(self, remote, destination):
        # Upstream must return /tasks/... or an HTTP URL, not a filesystem path.
        if not isinstance(remote, str) or not (remote.startswith("/tasks/") or remote.startswith(("http://", "https://"))):
            raise ValueError("Service cần trả URL /tasks/...; kiểm tra cấu hình endpoint.")
        destination = Path(destination)
        if destination.exists():
            raise FileExistsError(destination)
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with self.open(remote) as response, temporary.open("xb") as file:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > 1024 ** 3:
                        raise RuntimeError("File lớn hơn giới hạn tải 1 GiB.")
                    file.write(chunk)
            if not total:
                raise RuntimeError("File kết quả rỗng.")
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination


def fetch_result(client, task_id, folder):
    result = client.status(task_id)
    if result.get("state") != 1:
        raise RuntimeError(f"Task chưa hoàn thành, state={result.get('state')}; dùng status để kiểm tra.")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    assets = {}
    for index, url in enumerate(result.get("videos") or []):
        assets[f"video_{index+1}"] = str(client.download(url, folder / f"video_{index+1}.mp4").resolve())
    for field, name in (("audio_file", "voice.mp3"), ("subtitle_path", "captions.srt")):
        if result.get(field):
            assets[field] = str(client.download(result[field], folder / name).resolve())
    if not assets:
        raise RuntimeError("Task hoàn tất nhưng không có video/audio/subtitle để tải.")
    (folder / "assets.json").write_text(json.dumps(assets, ensure_ascii=False, indent=2), encoding="utf-8")
    return assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.environ.get("MPT_BASE_URL", "http://127.0.0.1:8080"))
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("script", "submit"):
        p = sub.add_parser(name)
        p.add_argument("request", type=Path)
        if name == "submit":
            p.add_argument("--kind", choices=["audio", "videos"], default="audio")
    p = sub.add_parser("status")
    p.add_argument("task_id")
    p = sub.add_parser("fetch")
    p.add_argument("task_id")
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    client = MoneyPrinter(args.base_url, os.environ.get("MPT_API_KEY"))
    if args.command in ("script", "submit"):
        payload = json.loads(args.request.read_text(encoding="utf-8-sig"))
        result = client.call("api/v1/scripts", payload) if args.command == "script" else client.submit(payload, args.kind)
    elif args.command == "status":
        result = client.status(args.task_id)
    else:
        result = fetch_result(client, args.task_id, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
