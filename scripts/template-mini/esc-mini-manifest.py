#!/usr/bin/env python3
"""On-demand ESC SSG dependency manifest. Never invoked by site-build.sh.

Only reports safe candidates. It neither compiles Astro nor publishes files.
Unknown output, source revision, marker, or CMS shape forces Full Build.
"""
from __future__ import annotations
import base64
import hashlib
import json
from pathlib import Path
import re

SHA = re.compile(r"^[0-9a-f]{40}$")
MARKER = re.compile(rb"<!--esc-mini-page:v1:([A-Za-z0-9_-]{10,65535})-->")
BLOCK_MARKER = re.compile(rb"<!--esc-mini-block:(start|end):v1:([A-Za-z0-9_-]{10,512})-->")
SLUG = re.compile(r"^(?:[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*)?$")
REVISION = re.compile(r"^[0-9a-f]{32}$")
MAX_CACHE_SIZE = 64 * 1024 * 1024
MAX_HTML_SIZE = 16 * 1024 * 1024
MAX_PAGES = 10000


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def load_json(path: Path, limit: int = MAX_CACHE_SIZE) -> tuple[dict, str]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Missing or unsafe dependency input")
    raw = path.read_bytes()
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Expected JSON dictionary")
    return result, sha256(raw)


def safe_slug(raw: object) -> str:
    if not isinstance(raw, str) or not SLUG.fullmatch(raw.strip("/")):
        raise ValueError("Unsafe SSG route")
    return raw.strip("/")


def parse_marker(raw: bytes) -> dict:
    matches = MARKER.findall(raw)
    if len(matches) != 1:
        raise ValueError("SSG HTML must declare exactly one dependency marker")
    encoded = matches[0]
    decoded = base64.urlsafe_b64decode(encoded + b"=" * (-len(encoded) % 4))
    if len(decoded) > 1048576:
        raise ValueError("Excessive dependency metadata")
    result = json.loads(decoded)
    if not isinstance(result, dict) or result.get("version") != 1:
        raise ValueError("Unsupported dependency marker")
    return result



def parse_blocks(raw: bytes, meta: dict) -> tuple[list[dict], bool]:
    """Bounded, cryptographically addressed fragments; never a renderer."""
    sources = meta.get("sources", [])
    if not isinstance(sources, list):
        raise ValueError("Invalid SSG fragment sources")
    declared = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("Invalid SSG fragment source")
        declared.add((str(source.get("table", "")).lower(), source.get("kind")))
    matches = list(BLOCK_MARKER.finditer(raw))
    if len(matches) > 2000 or raw.count(b"<!--esc-mini-block:") != len(matches):
        raise ValueError("Malformed or excessive fragment markers")
    opened = None
    seen = set()
    blocks = []
    for match in matches:
        encoded = match.group(2)
        decoded = base64.urlsafe_b64decode(encoded + b"=" * (-len(encoded) % 4))
        if base64.urlsafe_b64encode(decoded).rstrip(b"=") != encoded:
            raise ValueError("Noncanonical block marker")
        identity = json.loads(decoded)
        if (not isinstance(identity, dict)
            or set(identity) != {"version", "page_id", "table", "index", "kind"}
            or identity["version"] != 1
            or type(identity["page_id"]) is not int
            or identity["page_id"] != meta.get("page_id")
            or not isinstance(identity["table"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", identity["table"])
            or type(identity["index"]) is not int
            or not 0 <= identity["index"] <= 100000
            or identity["kind"] not in ("post", "product")
            or (identity["table"].lower(), identity["kind"]) not in declared):
            raise ValueError("Unrecognized SSG block identity")
        if match.group(1) == b"start":
            if opened is not None or encoded in seen:
                raise ValueError("Overlapping or duplicate SSG blocks")
            opened = (encoded, match.end(), identity)
            seen.add(encoded)
        else:
            if opened is None or opened[0] != encoded:
                raise ValueError("Unmatched SSG block end")
            _, begin, item = opened
            fragment = raw[begin:match.start()]
            if not fragment or len(fragment) > MAX_HTML_SIZE:
                raise ValueError("Empty or oversized fragment")
            blocks.append({
                "table": item["table"], "kind": item["kind"],
                "index": item["index"], "html_sha256": sha256(fragment),
            })
            opened = None
    if opened is not None:
        raise ValueError("Unclosed SSG block")
    observed = {(block["table"].lower(), block["kind"]) for block in blocks}
    return blocks, observed == declared


