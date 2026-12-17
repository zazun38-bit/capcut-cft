"""Compatibility entry point: use the new CapCut editor."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capcut_editor import main
if __name__ == "__main__":
    raise SystemExit(main())
