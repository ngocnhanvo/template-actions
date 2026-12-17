#!/usr/bin/env python3
"""Strict, offline ESC Mini HTML fragment patching. Does NOT render Astro or deploy.

The original deployed page is the immutable oracle: unchanged HTML bytes stay
unchanged, and a source fragment may be replaced only by its exact authenticated
Table/position identity. Publishing still needs the signed release allowlist.
"""
from __future__ import annotations

import base64
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("esc_mini_manifest", HERE / "esc-mini-manifest.py")
mini = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mini)

MAX_FRAGMENT = 4 * 1024 * 1024
MAX_REPLACEMENTS = 128


def _key(block: dict) -> tuple[str, str, int]:
    return (block["table"].lower(), block["kind"], block["index"])


def replace_document(original: bytes, page: dict,
                     replacements: dict[tuple[str, str, int], bytes]) -> bytes:
    """Return exact old page with only identified, verified Astro blocks replaced.

    The callers must render the NEW fragments using the original Astro component
    and refreshed CMS data and must verify parity of OLD components before use.
    No untrusted HTML, page-wide regex rewrite or inferred target paths.
    """
    if not isinstance(original, bytes) or len(original) > mini.MAX_HTML_SIZE:
        raise ValueError("Mini original HTML too large")
    if not isinstance(page, dict) or page.get("blocks_ready") is not True:
        raise ValueError("Unverified Mini page")
    if mini.sha256(original) != page.get("html_sha256"):
        raise ValueError("Mini HTML changed after SSG scan")
    metadata = mini.parse_marker(original)
    if metadata != page.get("metadata") or metadata.get("unsupported") is not False:
        raise ValueError("Mini SSG page identity changed")
    blocks, ready = mini.parse_blocks(original, metadata)
    if not ready or blocks != page.get("blocks"):
        raise ValueError("Mini block baseline mismatch")
    expected = {_key(block): block for block in blocks}
    if len(expected) != len(blocks):
        raise ValueError("Ambiguous Mini fragment identity")
    if (not isinstance(replacements, dict)
        or not 0 < len(replacements) <= MAX_REPLACEMENTS
        or any(not isinstance(k, tuple) or len(k) != 3 or k not in expected
               or not isinstance(fragment, bytes)
               or not 0 < len(fragment) <= MAX_FRAGMENT
               or b"<!--esc-mini-" in fragment
               for k, fragment in replacements.items())):
        raise ValueError("Untrusted Mini fragment replacement")
    matches = list(mini.BLOCK_MARKER.finditer(original))
    if len(matches) != len(blocks) * 2:
        raise ValueError("Mini fragments do not match baseline")
    parts = []
    cursor = 0
    seen = set()
    for start, end in zip(matches[::2], matches[1::2]):
        if start.group(1) != b"start" or end.group(1) != b"end":
            raise ValueError("Broken Mini paired marker")
        encoded = start.group(2)
        if end.group(2) != encoded:
            raise ValueError("Mini source block identity mismatch")
        identity = json.loads(base64.urlsafe_b64decode(
            encoded + b"=" * (-len(encoded) % 4)))
        key = _key(identity)
        if key in seen or key not in expected:
            raise ValueError("Unexpected or duplicate Mini block")
        seen.add(key)
        old = original[start.end():end.start()]
        if mini.sha256(old) != expected[key]["html_sha256"]:
            raise ValueError("Mini source fragment SHA changed")
        parts.append(original[cursor:start.end()])
        parts.append(replacements.get(key, old))
        cursor = end.start()
    if not set(replacements).issubset(seen):
        raise ValueError("Missing Mini replacement target")
    parts.append(original[cursor:])
    updated = b"".join(parts)
    if len(updated) > mini.MAX_HTML_SIZE:
        raise ValueError("Mini updated HTML too large")
    if mini.parse_marker(updated) != metadata:
        raise ValueError("Mini page marker was modified")
    new_blocks, new_ready = mini.parse_blocks(updated, metadata)
    if not new_ready or [_key(block) for block in new_blocks] != list(expected):
        raise ValueError("Mini updated fragment boundaries invalid")
    for block in new_blocks:
        key = _key(block)
        new_digest = mini.sha256(replacements[key]) if key in replacements else expected[key]["html_sha256"]
        if block["html_sha256"] != new_digest:
            raise ValueError("Mini unintended block mutation")
    return updated


def permitted_html_path(raw: object) -> bool:
    if not isinstance(raw, str) or len(raw) > 230:
        return False
    # WordPress SSG pages only. Never write standalone HTML, PHP or server bundles.
    if raw != "index.html" and not (
        raw.endswith("/index.html") or raw.endswith(".html")):
        return False
    parts = raw.split("/")
    return all(part and part not in (".", "..") and not part.startswith(".")
               and all(ch.isalnum() and ch.isascii() or ch in "_-." for ch in part)
               for part in parts)


