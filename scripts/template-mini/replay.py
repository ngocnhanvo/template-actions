#!/usr/bin/env python3
"""Offline staging replay. No WordPress writes, signing, deployment or Full dispatch."""
import argparse
import base64
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

HERE = Path(__file__).parent

def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

mini = load("esc-mini-manifest")
patch = load("esc-mini-html")
PROOF = ("complete_ssg_inventory", "no_unmapped_cms_consumers", "original_renderer",
         "no_affected_companion_assets")
DATA = "data/cms-products.json"
EVENT_LIMIT = 256


def child(root, relative, limit):
    if not isinstance(relative, str) or not relative:
        raise ValueError("invalid proof path")
    current = root
    for part in relative.split("/"):
        if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part):
            raise ValueError("invalid proof path")
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink in proof path")
    if not current.is_file() or current.stat().st_size > limit:
        raise ValueError("missing or too large: " + relative)
    return current.read_bytes()


def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def inventory(root):
    result = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        if any((base / name).is_symlink() for name in dirs + files):
            raise ValueError("baseline contains symlinks")
        result.extend((base / name).relative_to(root).as_posix()
                      for name in files if name.lower().endswith(".html"))
        if len(result) > 10000:
            raise ValueError("too many HTML outputs")
    return set(result)


def page_info(raw):
    meta = mini.parse_marker(raw)
    if meta.get("unsupported") is not False or type(meta.get("page_id")) is not int or meta["page_id"] <= 0:
        raise ValueError("unproven SSG page")
    sources = {}
    for src in meta["sources"]:
        key = (src["table"].lower(), src["kind"])
        ids = src.get("ids", [])
        if (not re.fullmatch(r"[a-z0-9_-]{1,100}", key[0]) or key in sources
            or src["kind"] not in {"post", "product"} or src.get("origin") == "contract"
            or src.get("scope", "ids") != "ids" or src.get("render", "build") != "build"
            or not isinstance(ids, list) or not ids
            or any(type(i) is not int or i <= 0 for i in ids)):
            raise ValueError("ambiguous or unverified Table dependency")
        sources[key] = set(ids)
    blocks, ready = mini.parse_blocks(raw, meta)
    if not ready:
        raise ValueError("missing original component boundaries")
    return {"metadata": meta, "html_sha256": mini.sha256(raw),
            "blocks": blocks, "blocks_ready": True}, sources


def stable_catalog(old, new, ids):
    a, b = unique_json(old), unique_json(new)
    def identity(rows):
        if not isinstance(rows, list) or len(rows) > 100000:
            raise ValueError("unrecognized Template catalog shape")
        keys = []
        for row in rows:
            if not isinstance(row, dict) or not re.fullmatch(r"[1-9][0-9]{0,14}", str(row.get("_id", ""))):
                raise ValueError("invalid product identity")
            keys.append(int(row["_id"]))
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate catalog product ID")
        return keys
    keys = identity(a)
    if keys != identity(b) or not ids.issubset(set(keys)):
        raise ValueError("changed product inventory/order requires Full")
    allowed = {"itemName", "itemPrice", "itemPriceRegister", "itemPriceRenew",
               "itemPriceRegisterSale", "itemPriceRenewSale"}
    for pid, before, after in zip(keys, a, b):
        if pid not in ids:
            if before != after:
                raise ValueError("product outside this event changed")
            continue
        if (not isinstance(before.get("slug"), dict) or not before["slug"] or set(before) != set(after)
            or any(before[f] != after[f] and f not in allowed for f in before)):
            raise ValueError("changed product route, locale or non-price/title dependency")
        for key in allowed & before.keys():
            if (not isinstance(before[key], dict) or not isinstance(after[key], dict)
                or set(before[key]) != set(after[key])
                or any(not isinstance(v, (str, int, float)) or type(v) is bool for v in after[key].values())):
                raise ValueError("changed variant field or language set")


def renderer_pairs(raw):
    output = unique_json(raw)
    items = output.get("items")
    if output.get("version") != 2 or not isinstance(items, list) or len(items) > 150:
        raise ValueError("unrecognized fragment compiler receipt")
    result = {}
    for item in items:
        key = (item["pageId"], item["lang"], item["table"].lower(), item["index"], item["role"])
        if (type(key[0]) is not int or key[0] <= 0 or key[1] not in {"vi", "en"}
            or not re.fullmatch(r"[a-z0-9_-]{1,100}", key[2]) or type(key[3]) is not int
            or key[3] < 0 or key[4] not in {"baseline", "updated"} or key in result):
            raise ValueError("invalid/ambiguous renderer output")
        html = base64.b64decode(item["htmlBase64"], validate=True)
        if not 0 < len(html) <= patch.MAX_FRAGMENT or b"<!--esc-mini-" in html:
            raise ValueError("unsafe renderer output")
        result[key] = html
    return result


def stage(baseline, evidence, proof, snapshot):
    sha = proof.get("source_sha")
    if (proof.get("schema") != 1 or proof.get("site") != "template-staging"
        or not isinstance(sha, str) or not mini.SHA.fullmatch(sha)
        or proof.get("renderer_source_sha") != sha
        or not all(proof.get(gate) is True for gate in PROOF)):
        raise ValueError("missing same-source renderer and complete staging inventory")
    if (snapshot.get("schema") != 1 or snapshot.get("site") != "template-staging"
        or snapshot.get("incomplete") is not False):
        raise ValueError("unknown/incomplete CMS journal")
    events = snapshot.get("events")
    if not isinstance(events, list) or not 1 <= len(events) <= EVENT_LIMIT:
        raise ValueError("missing or oversized event snapshot")
    ids, kinds, revisions = set(), set(), set()
    for event in events:
        if (not isinstance(event, dict) or event.get("type") not in {"post", "product"}
            or event.get("action") != "modify" or type(event.get("id")) is not int or event["id"] <= 0
            or not isinstance(event.get("revision"), str) or not mini.REVISION.fullmatch(event["revision"])
            or event["id"] in ids or event["revision"] in revisions):
            raise ValueError("unknown/structural CMS change")
        ids.add(event["id"]); kinds.add(event["type"]); revisions.add(event["revision"])
    if len(kinds) != 1:
        raise ValueError("mixed CMS event kinds")
    kind = next(iter(kinds))
    if proof.get("snapshot_sha256") != mini.sha256(json.dumps(
            snapshot, sort_keys=True, separators=(",", ":")).encode()):
        raise ValueError("renderer snapshot drift")
    pages = proof["pages"]
    if not isinstance(pages, dict) or not pages or set(pages) != inventory(baseline):
        raise ValueError("unmapped HTML in baseline")
    pairs = None
    if "fragment_sha256" in proof:
        raw = child(evidence, "fragments.json", mini.MAX_CACHE_SIZE)
        if mini.sha256(raw) != proof["fragment_sha256"]:
            raise ValueError("fragment compiler receipt drift")
        pairs = renderer_pairs(raw)
        if not isinstance(proof.get("page_languages"), dict) or set(pages) != set(proof["page_languages"]):
            raise ValueError("missing explicit locale bindings")
    elif set(pages) != inventory(evidence / "before") or set(pages) != inventory(evidence / "after"):
        raise ValueError("renderer changed the route inventory")
    overlaysafe = proof.get("independent_html", {})
    if (not isinstance(overlaysafe, dict) or set(overlaysafe) - set(pages)
        or any(not isinstance(v, dict) or v.get("sha256") != pages[k]
               or v.get("independent_of") != ["post", "product"]
               for k, v in overlaysafe.items())
        or set(overlaysafe) == set(pages)):
        raise ValueError("unverified standalone HTML")
    overlay = {}
    marker_ids = set()
    for path, expected in sorted(pages.items()):
        if not patch.permitted_html_path(path):
            raise ValueError("unsafe HTML path")
        old = child(baseline, path, mini.MAX_HTML_SIZE)
        if not isinstance(expected, str) or mini.sha256(old) != expected:
            raise ValueError("baseline release drift")
        if path in overlaysafe:
            if b"<!--esc-mini-" in old:
                raise ValueError("a marked page cannot be declared standalone")
            if pairs is None and (child(evidence, "before/" + path, mini.MAX_HTML_SIZE) != old
                                 or child(evidence, "after/" + path, mini.MAX_HTML_SIZE) != old):
                raise ValueError("independent standalone HTML changed")
            continue
        if pairs is not None:
            page, sources = page_info(old)
            lang = proof["page_languages"][path]
            if lang not in {"vi", "en"}:
                raise ValueError("invalid locale")
            ident = (page["metadata"]["page_id"], lang)
            if ident in marker_ids:
                raise ValueError("ambiguous localized page identity")
            marker_ids.add(ident)
            changes = {}
            for block in page["blocks"]:
                key = patch._key(block)
                if key[1] != kind or not (ids & sources[key[:2]]):
                    continue
                entry = ident + (key[0], key[2])
                before = pairs.pop(entry + ("baseline",), None)
                after = pairs.pop(entry + ("updated",), None)
                if before is None or after is None or mini.sha256(before) != block["html_sha256"]:
                    raise ValueError("missing fragment pair or old component parity failure")
                changes[key] = after
            if changes:
                updated = patch.replace_document(old, page, changes)
                if updated != old:
                    overlay[path] = updated
            continue
        # No diff bypass: the old render must exactly match the archived Full.
        if child(evidence, "before/" + path, mini.MAX_HTML_SIZE) != old:
            raise ValueError("old Astro render did not match Full byte-for-byte")
        fresh = child(evidence, "after/" + path, mini.MAX_HTML_SIZE)
        page, sources = page_info(old)
        after, after_sources = page_info(fresh)
        meta = page["metadata"]
        seen_key = (meta["page_id"], meta.get("slug"))
        if seen_key in marker_ids or not isinstance(seen_key[1], str):
            raise ValueError("duplicate or invalid page identity")
        marker_ids.add(seen_key)
        if sources != after_sources or meta != after["metadata"]:
            raise ValueError("changed fragment dependencies")
        selected = {key for key, scope in sources.items() if key[1] == kind and ids & scope}
        replacements = {}
        matches = list(mini.BLOCK_MARKER.finditer(fresh))
        for i, block in enumerate(after["blocks"]):
            key = patch._key(block)
            if key[:2] in selected:
                replacements[key] = fresh[matches[2*i].end():matches[2*i+1].start()]
        updated = patch.replace_document(old, page, replacements) if replacements else old
        if updated != fresh:
            raise ValueError("fresh Astro output changed outside the selected blocks")
        if updated != old:
            overlay[path] = updated
    if pairs:
        raise ValueError("unexpected unused renderer output")
    if kind == "product":
        old = child(baseline, DATA, mini.MAX_CACHE_SIZE)
        if mini.sha256(old) != proof.get("catalog_sha256") or child(evidence, "before/" + DATA, mini.MAX_CACHE_SIZE) != old:
            raise ValueError("catalog baseline drift")
        new = child(evidence, "after/" + DATA, mini.MAX_CACHE_SIZE)
        stable_catalog(old, new, ids)
        if new != old:
            overlay[DATA] = new
    if len(overlay) > 128 or sum(map(len, overlay.values())) > mini.MAX_CACHE_SIZE:
        raise ValueError("overlay exceeds staging budget")
    return (kind.upper() + "_MINI" if overlay else "SKIP"), overlay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "evidence", "proof", "snapshot", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    a = parser.parse_args()
    try:
        if os.environ.get("TEMPLATE_MINI_STAGING") != "1":
            raise ValueError("staging flag is off")
        if a.output.exists() or a.output.is_symlink():
            raise ValueError("output already exists")
        if any(not root.is_dir() or root.is_symlink() or root.resolve() != root.absolute()
               for root in (a.baseline, a.evidence)):
            raise ValueError("invalid staging directory")
        for root in (a.baseline, a.evidence):
            if a.output.resolve().is_relative_to(root.resolve()):
                raise ValueError("staging output must be separate")
        def get_file(path):
            return unique_json(child(path.parent, path.name, 1024 * 1024))
        mode, overlay = stage(a.baseline, a.evidence, get_file(a.proof), get_file(a.snapshot))
        if overlay:
            temp = Path(tempfile.mkdtemp(prefix=".mini-", dir=a.output.parent))
            try:
                for rel, data in overlay.items():
                    p = temp / rel
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(data)
                # Publish only the offline QA directory, not a site release.
                a.output.mkdir()
                try:
                    temp.rename(a.output)
                except OSError:
                    a.output.rmdir()
                    raise
            finally:
                if temp.exists():
                    shutil.rmtree(temp)
        print(json.dumps({"mode": mode, "paths": sorted(overlay), "staging_only": True}))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        print(json.dumps({"mode": "FULL", "reason": str(exc), "staging_only": True}))
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
