"""Compare only signed Live Build identity and retain cached image outputs."""
import json
import re
import sys
from pathlib import Path


def fingerprint(path: Path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or type(value.get("supported")) is not bool:
        raise ValueError("Malformed signed Live Build capture")
    if not isinstance(value.get("host"), str) or not value["host"] or not isinstance(value.get("target"), str) or not value["target"]:
        raise ValueError("Missing signed tenant identity")
    epoch = value.get("epoch")
    if epoch is not None and (not isinstance(epoch, str) or not re.fullmatch(r"[0-9a-f]{32}", epoch)):
        raise ValueError("Malformed signed Live Build epoch")
    if not value["supported"] and epoch is not None:
        raise ValueError("Unsupported Live Build epoch")
    return {key: value.get(key) for key in ("supported", "epoch", "host", "target")}


def needs_refresh(capture, stamp):
    current = fingerprint(capture)
    if not current["supported"] or current["epoch"] is None:
        return False
    try:
        previous = fingerprint(stamp)
    except (OSError, ValueError):
        return True
    return current != previous


if __name__ == "__main__":
    capture, stamp = map(Path, sys.argv[1:3])
    print("true" if needs_refresh(capture, stamp) else "false")
