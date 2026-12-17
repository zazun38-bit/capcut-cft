"""Embed an approved EDL in a standalone Python file for a one-command handoff."""
from __future__ import annotations
import argparse
import json
from pathlib import Path


def export(plan_path, output):
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8-sig"))
    if not isinstance(plan, dict) or not plan.get("clips"):
        raise ValueError("Plan cần clips.")
    # Paths in the embedded plan are relative to the delivered script, not this source JSON.
    source = (Path(__file__).resolve().parents[1] / "capcut_editor.py").read_text(encoding="utf-8")
    embedded = "EDIT_PLAN = json.loads(" + repr(json.dumps(plan, ensure_ascii=False)) + ")"
    source = source.replace("EDIT_PLAN = None", embedded, 1)
    compile(source, str(output), "exec")
    with Path(output).open("x", encoding="utf-8", newline="\n") as file:
        file.write(source)
    return Path(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export(args.plan, args.output))
