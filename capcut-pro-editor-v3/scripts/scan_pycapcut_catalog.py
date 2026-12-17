#!/usr/bin/env python3
"""Scan all real Enums (Effects, Transitions, Filters, Animations, Masks...)
and public class method signatures in the locally installed pycapcut package.

Outputs:
  - editor_assets/pycapcut_catalog.json  (full machine-readable catalog)
  - editor_assets/pycapcut_summary.md    (compact report for reviewing/sharing)
"""
from __future__ import annotations

import argparse
import enum
import importlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import pkgutil
import sys

ROOT = Path(__file__).resolve().parents[1]


def configure_console_utf8():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def serialize_value(val, depth=0):
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, enum.Enum):
        return val.name
    if depth > 3:
        return repr(val)
    if isinstance(val, (list, tuple)):
        return [serialize_value(item, depth + 1) for item in val]
    if isinstance(val, dict):
        return {str(k): serialize_value(v, depth + 1) for k, v in val.items()}
    data = {}
    for attr in dir(val):
        if attr.startswith("_"):
            continue
        try:
            attr_val = getattr(val, attr)
        except Exception:
            continue
        if callable(attr_val):
            continue
        data[attr] = serialize_value(attr_val, depth + 1)
    return data if data else repr(val)


def extract_member_meta(member: enum.Enum) -> dict:
    raw = serialize_value(member.value)
    entry = {"name": member.name}
    if isinstance(raw, dict):
        # Keep key metadata compact and deterministic.
        for key in ("name", "is_vip", "duration", "resource_id", "effect_id", "params"):
            if key in raw:
                entry[key] = raw[key]
        if len(entry) == 1:
            entry["meta"] = raw
    else:
        entry["value"] = raw
    return entry


def collect_enums_and_classes(pkg):
    enums: dict[str, dict] = {}
    classes: dict[str, dict] = {}
    seen_enum_objs = set()
    seen_class_objs = set()

    def scan_module(mod, exposed_top_level: bool):
        for attr_name, obj in inspect.getmembers(mod, inspect.isclass):
            if attr_name.startswith("_"):
                continue
            if issubclass(obj, enum.Enum) and obj is not enum.Enum:
                if obj in seen_enum_objs:
                    if exposed_top_level and attr_name in enums:
                        enums[attr_name]["top_level"] = True
                    continue
                seen_enum_objs.add(obj)
                members = [extract_member_meta(m) for m in obj]
                free_count = sum(1 for m in members if m.get("is_vip") is False)
                vip_count = sum(1 for m in members if m.get("is_vip") is True)
                key = attr_name if attr_name not in enums else f"{mod.__name__}.{attr_name}"
                enums[key] = {
                    "class": obj.__name__,
                    "module": obj.__module__,
                    "top_level": exposed_top_level,
                    "total": len(members),
                    "free_count": free_count,
                    "vip_count": vip_count,
                    "members": members,
                }
            elif exposed_top_level and obj.__module__.startswith(pkg.__name__):
                if obj in seen_class_objs:
                    continue
                seen_class_objs.add(obj)
                methods = {}
                for m_name in dir(obj):
                    if m_name.startswith("_") and m_name != "__init__":
                        continue
                    try:
                        m_obj = getattr(obj, m_name)
                    except Exception:
                        continue
                    if not callable(m_obj):
                        continue
                    try:
                        methods[m_name] = str(inspect.signature(m_obj))
                    except (TypeError, ValueError):
                        methods[m_name] = "(...)"
                classes[attr_name] = {
                    "module": obj.__module__,
                    "methods": dict(sorted(methods.items())),
                }

    # 1. Scan public top-level pycapcut exports first.
    scan_module(pkg, exposed_top_level=True)

    # 2. Scan submodules to discover hidden/internal enum groups (e.g., CapCut/Jianying split).
    if hasattr(pkg, "__path__"):
        for mod_info in pkgutil.walk_packages(pkg.__path__, prefix=pkg.__name__ + "."):
            try:
                submod = importlib.import_module(mod_info.name)
            except Exception:
                continue
            scan_module(submod, exposed_top_level=False)

    return dict(sorted(enums.items())), dict(sorted(classes.items()))


def build_markdown_summary(version: str, enums: dict, classes: dict, max_samples: int = 25) -> str:
    lines = [
        f"# pycapcut {version} — Real Local Catalog Summary",
        "",
        "## 1. Enum Groups (Effects / Transitions / Filters / Animations / Masks)",
        "",
        "| Enum Group | Top-Level | Total | Free | VIP/Pro | Sample Free / First Names |",
        "| :--- | :---: | ---: | ---: | ---: | :--- |",
    ]
    for group_name, info in enums.items():
        members = info["members"]
        free_names = [m["name"] for m in members if m.get("is_vip") is False]
        pool = free_names if free_names else [m["name"] for m in members]
        samples = ", ".join(f"`{n}`" for n in pool[:max_samples])
        if len(pool) > max_samples:
            samples += f" ... (+{len(pool) - max_samples})"
        top = "Yes" if info["top_level"] else f"No (`{info['module']}`)"
        lines.append(
            f"| `{group_name}` | {top} | {info['total']} | {info['free_count']} | {info['vip_count']} | {samples} |"
        )

    lines += [
        "",
        "## 2. Public Class API Signatures (Top-Level)",
        "",
    ]
    for cls_name, info in classes.items():
        lines.append(f"### `{cls_name}` (`{info['module']}`)")
        for m_name, sig in info["methods"].items():
            lines.append(f"- `{m_name}{sig}`")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def main(argv=None):
    configure_console_utf8()
    parser = argparse.ArgumentParser(description="Scan real pycapcut enums and API signatures.")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "editor_assets")
    parser.add_argument("--samples", type=int, default=25, help="Sample names per enum in Markdown summary")
    args = parser.parse_args(argv)

    try:
        import pycapcut as cc
    except ImportError as exc:
        print(
            "[ERROR] Chưa tìm thấy pycapcut trong Python đang chạy.\n"
            "Hãy chạy bằng venv của project: .\\.cft-editor-venv\\Scripts\\python.exe scripts\\scan_pycapcut_catalog.py",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc

    try:
        version = importlib.metadata.version("pycapcut")
    except importlib.metadata.PackageNotFoundError:
        version = getattr(cc, "__version__", "unknown")

    enums, classes = collect_enums_and_classes(cc)
    catalog = {
        "pycapcut_version": version,
        "python_version": sys.version.split()[0],
        "enum_count": len(enums),
        "class_count": len(classes),
        "enums": enums,
        "classes": classes,
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.out_dir / "pycapcut_catalog.json"
    md_path = args.out_dir / "pycapcut_summary.md"

    json_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(build_markdown_summary(version, enums, classes, args.samples), encoding="utf-8")

    print(f"[OK] pycapcut=={version} | {len(enums)} enum groups | {len(classes)} public classes")
    for name, info in enums.items():
        print(f"  - {name:28s} total={info['total']:4d} | free={info['free_count']:4d} | vip={info['vip_count']:4d}")
    print(f"\nSaved full JSON : {json_path}")
    print(f"Saved summary MD: {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())