#!/usr/bin/env python3
"""Signed Astro ZIP deployment for TEMPLATE. Uses the inherited SOURCE_REPO_PAT token.

verify: read-only readiness + signed target check, before FTP upload.
manifest: authenticated inventory for optional image/public static reuse.
unpack: verify artifact identity, then POST an authenticated unzip instruction.
"""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
from zipfile import ZipFile

READY = "TEMPLATE_ASTRO_UNZIP_PROTOCOL=2"
EPOCH_FILE = Path('source/.template-live-epoch.json')
ORIGIN_PATTERN = re.compile(r"^[a-z0-9][a-z0-9.-]*[a-z0-9]$")
TARGET_PATTERN = re.compile(r"^/domains/[A-Za-z0-9.-]+/public_html/$")


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Deploy endpoint unexpectedly redirected")


OPENER = build_opener(RejectRedirect)


def env_value(text, name):
    matches = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:].strip()
        if line.startswith(name + "="):
            value = line.split("=", 1)[1].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            matches.append(value)
    if len(matches) != 1 or not matches[0]:
        raise ValueError("Exactly one " + name + " must appear in ENV_FILE")
    return matches[0]


def validate_url(raw):
    parsed = urlsplit(raw)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or parsed.port not in (None, 443)
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("Expected an HTTPS origin URL without paths or query strings")
    host = parsed.hostname.lower()
    if not ORIGIN_PATTERN.fullmatch(host) or "." not in host or ".." in host:
        raise ValueError("Invalid domain name in ENV_FILE")
    return "https://" + parsed.netloc, host


def request(url, body=None, headers=None, timeout=20):
    method = "POST" if body is not None else "GET"
    req = Request(url, data=body, headers=headers or {}, method=method)
    try:
        with OPENER.open(req, timeout=timeout) as response:
            # Both bounded inventories may each contain 5000 entries. Read the
            # combined JSON completely while retaining an explicit memory limit.
            raw = response.read(4194305)
            if len(raw) > 4194304:
                raise RuntimeError("Unpack response exceeds 4 MiB limit")
            return raw.decode("utf-8")
    except HTTPError as exc:
        if exc.code == 406:
            # Do not fall back to unsigned transport or evade the WAF. Make
            # the exact blocking layer visible to the operator.
            raise RuntimeError("Unpack server returned HTTP 406: check signed JSON request in ModSecurity; deployment not activated") from exc
        detail = exc.read(1000).decode("utf-8", "replace")
        raise RuntimeError("Unpack server returned HTTP %s: %s" % (exc.code, detail)) from exc
    except URLError as exc:
        raise RuntimeError("Cannot reach unzip endpoint: %s" % exc.reason) from exc


def signed_post(endpoint, token, data, timeout):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    timestamp = str(int(time.time()))
    signature = hmac.new(token.encode("utf-8"), timestamp.encode("ascii") + b"\n" + raw, hashlib.sha256).hexdigest()
    response = request(
        endpoint,
        body=raw,
        headers={
            "Content-Type": "application/json",
            "X-Esc-Deploy-Timestamp": timestamp,
            "X-Esc-Deploy-Signature": signature,
        },
        timeout=timeout,
    )
    parsed = json.loads(response)
    if not isinstance(parsed, dict) or parsed.get("ok") is not True or parsed.get("protocol") != 2:
        raise RuntimeError("Server did not confirm signed unzip protocol v2")
    return parsed


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("verify", "manifest", "unpack"):
        raise ValueError("Usage: template-remote-unzip.py verify|manifest|unpack")
    mode = sys.argv[1]
    config = os.environ["ENV_FILE"]
    client_url = env_value(config, "WC_URL_CLIENT")
    admin_url = env_value(config, "WC_URL")
    _, client_host = validate_url(client_url)
    backend, _ = validate_url(admin_url)
    # TEMPLATE origin is WordPress-managed; a domain migration changes ENV_FILE,
    # not this deploy tool. The signed TEMPLATE-only PHP endpoint verifies the
    # tenant, WordPress-managed frontend domain and FTP destination.
    if not backend or backend == client_url:
        raise ValueError("Invalid TEMPLATE WordPress origin")
    ftp_target = os.environ["ASTRO_FTP_TARGET"].strip()
    derived = "/domains/%s/public_html/" % client_host
    if not TARGET_PATTERN.fullmatch(ftp_target) or ".." in ftp_target or "//" in ftp_target:
        raise ValueError("FTP destination must be an explicit website public_html path")
    explicit_override = os.environ.get("FTP_ASTRO_DIR", "").strip()
    # This path is configured per-project and must exactly correspond to the
    # WordPress-administered frontend origin. Never infer deployment from caller.
    if ftp_target != derived:
        raise ValueError("TEMPLATE FTP target differs from configured frontend origin")
    token = os.environ["SOURCE_REPO_PAT"]
    if len(token) < 20:
        raise ValueError("Existing SOURCE_REPO_PAT is unavailable")
    common = {
        "host": client_host,
        "target": ftp_target,
        "allow_override": bool(explicit_override and ftp_target != derived),
    }

    if mode == "verify":
        marker = request(backend + "/template-unzip-v2.ready", timeout=12).strip()
        if marker != READY:
            raise RuntimeError("unzip-v2.ready is missing or incorrect; deploy the PHP endpoint first")
        result = signed_post(backend + "/template-unzip.php", token, {"action": "check", **common}, 30)
        if result.get("host") != client_host or result.get("target") != ftp_target:
            raise RuntimeError("Remote WordPress unzip target does not match the verified FTP target")
        epoch = result.get("live_epoch")
        if epoch is not None and (not isinstance(epoch, str) or not re.fullmatch("[0-9a-f]{32}", epoch)):
            raise RuntimeError("Malformed signed Template Live Build epoch")
        # Capture before build, never immediately before unzip. Missing field
        # denotes a legacy receiver and cannot qualify a live-enabled artifact.
        if EPOCH_FILE.parent.is_dir():
            EPOCH_FILE.write_text(json.dumps({"supported": "live_epoch" in result, "epoch": epoch,
                "host": client_host, "target": ftp_target,
                "ftps_chunks_v1": result.get("ftps_chunks_v1") is True}, sort_keys=True), encoding="utf-8")
        print("SIGNED_UNZIP_PREFLIGHT_OK: %s" % ftp_target)
        return

    if mode == "manifest":
        # Existing v2 PHP may not yet support manifest. Only this one expected
        # compatibility response causes FULL ZIP fallback (never auth failure).
        try:
            result = signed_post(backend + "/template-unzip.php", token,
                                 {"action": "image_manifest", **common}, 30)
        except RuntimeError as error:
            detail = str(error)
            if ("HTTP 400" in detail and "Invalid archive checksum" in detail) or (
                    "HTTP 409" in detail and "Image manifest unavailable" in detail):
                print("TEMPLATE_IMAGE_DELTA=FULL_FALLBACK (remote manifest unavailable)")
                return
            raise
        if result.get("host") != client_host or result.get("target") != ftp_target:
            raise RuntimeError("Signed image inventory came from unexpected frontend")
        images = result.get("images")
        if not isinstance(images, dict) or len(images) > 5000:
            raise RuntimeError("Invalid signed image inventory")
        total = 0
        for name, meta in images.items():
            if not isinstance(name, str) or len(name) > 240:
                raise RuntimeError("Invalid image name")
            pieces = name.split("/")
            if (not all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", p)
                        and p not in (".", "..") for p in pieces) or
                    not isinstance(meta, dict) or type(meta.get("size")) is not int or
                    meta["size"] < 0 or meta["size"] > 26214400 or
                    not isinstance(meta.get("sha256"), str) or
                    not re.fullmatch("[0-9a-f]{64}", meta["sha256"])):
                raise RuntimeError("Invalid signed image inventory item")
            total += meta["size"]
            if total > 524288000:
                raise RuntimeError("Signed image inventory too large")
        inventory = {"images": images}
        # The signed PHP inventory may optionally include client-only HTML,
        # CSS, JS and public JSON. Older PHP has no 'static' key: full ZIP fallback.
        static = result.get("static")
        if static is not None:
            if not isinstance(static, dict) or len(static) > 5000:
                raise RuntimeError("Invalid signed static inventory")
            static_bytes = 0
            for name, meta in static.items():
                if (not isinstance(name, str) or len(name) > 240 or name == "index.html"
                    or name.startswith("images/")
                    or not re.search(r"\.(?:html|css|js|json)$", name)):
                    raise RuntimeError("Invalid signed static asset name")
                pieces = name.split("/")
                if (not all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", p)
                            and p not in (".", "..") for p in pieces)
                    or not isinstance(meta, dict) or type(meta.get("size")) is not int
                    or meta["size"] < 0 or meta["size"] > 26214400
                    or not isinstance(meta.get("sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", meta["sha256"])):
                    raise RuntimeError("Invalid signed static asset digest")
                static_bytes += meta["size"]
                if static_bytes > 104857600:
                    raise RuntimeError("Signed static inventory too large")
            inventory["static"] = static
            print("TEMPLATE_STATIC_DELTA_REMOTE_FILES=%d remote_bytes=%d" %
                  (len(static), static_bytes))
        target_file = Path("source/.template-remote-image-manifest.json")
        if not target_file.parent.is_dir():
            raise RuntimeError("Expected checked-out production source directory")
        target_file.write_text(json.dumps(inventory, sort_keys=True),
                               encoding="utf-8")
        print("TEMPLATE_IMAGE_DELTA_REMOTE_IMAGES=%d remote_bytes=%d" % (len(images), total))
        return

    archive = Path(os.environ.get("ZIP_PATH", "source/upload/template-astro.zip"))
    if not archive.is_file():
        raise ValueError("No Astro deployment ZIP exists")
    # Archived recovery ZIPs from a previous domain must not be deployed to a new domain.
    with ZipFile(archive) as zf:
        needs_fence = "client/data/template-live-mounts.json" in zf.namelist()
        if "template-static-delta.json" in zf.namelist():
            static_delta=json.loads(zf.read("template-static-delta.json"))
            needs_fence=needs_fence or "data/template-live-mounts.json" in static_delta.get("reuse",[])
        staging = os.environ.get("TEMPLATE_STAGING_SOURCE") == "github"
        production = os.environ.get("TEMPLATE_PRODUCTION_SOURCE") == "master"
        if staging and production:
            raise ValueError("Ambiguous TEMPLATE deployment source")
        if staging or production:
            # Both modern deployment paths are credential-free signed ZIPs.
            # The marker name remains compatible with the existing PHP
            # atomic activation and sitemap revision hand-off protocol.
            if ".env" in zf.namelist():
                raise ValueError("Refusing TEMPLATE deploy archive containing public-root .env")
            manifest = json.loads(zf.read("template-staging-build.json").decode("utf-8"))
            expected_branch = "master" if production else "github"
            commit = os.environ.get("TEMPLATE_DEPLOY_COMMIT" if production else "TEMPLATE_STAGING_COMMIT", "")
            if (manifest.get("branch") != expected_branch
                    or manifest.get("commit") != commit
                    or not re.fullmatch(r"[0-9a-f]{40}", commit)
                    or manifest.get("target") != client_host
                    or ftp_target != derived):
                raise ValueError("Unsigned or mismatched TEMPLATE source provenance")
        else:
            packaged_env = zf.read(".env").decode("utf-8")
            packaged_url = env_value(packaged_env, "WC_URL_CLIENT")
            if validate_url(packaged_url)[1] != client_host:
                raise ValueError("Archived ZIP was built for a different frontend domain")
        if "server/entry.mjs" not in zf.namelist():
            raise ValueError("Deployment ZIP is missing Astro server entry")
        if "client/index.html" not in zf.namelist():
            raise ValueError("Deployment ZIP missing Astro client index")
    sha = hashlib.sha256()
    with archive.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha.update(chunk)
    expected = sha.hexdigest()
    epoch_fields = {}
    supports_chunks = False
    if EPOCH_FILE.is_file():
        captured = json.loads(EPOCH_FILE.read_text(encoding="utf-8"))
        epoch = captured.get("epoch")
        if (captured.get("host") != client_host or captured.get("target") != ftp_target
                or type(captured.get("supported")) is not bool
                or (epoch is not None and (not isinstance(epoch,str) or not re.fullmatch("[0-9a-f]{32}",epoch)))):
            raise RuntimeError("Invalid captured Template Live Build epoch")
        if not captured["supported"] and needs_fence:
            raise RuntimeError("Live Build artifact needs an upgraded signed receiver; not deploying")
        supports_chunks = captured.get("ftps_chunks_v1") is True
        if captured["supported"]:
            epoch_fields["live_epoch"] = epoch
    elif needs_fence:
        raise RuntimeError("Missing signed pre-build Live Build epoch; not deploying")
    chunk_fields = {}
    chunk_ticket_path = Path("source/.template-ftps-chunks.json")
    if chunk_ticket_path.exists() or chunk_ticket_path.is_symlink():
        if not supports_chunks or chunk_ticket_path.is_symlink() or not chunk_ticket_path.is_file():
            raise RuntimeError("FTPS chunk ticket requires signed receiver support")
        ticket = json.loads(chunk_ticket_path.read_text(encoding="utf-8"))
        if not isinstance(ticket, dict):
            raise RuntimeError("Invalid local FTPS chunk ticket")
        count, sizes = ticket.get("chunk_count"), ticket.get("chunk_sizes")
        if (ticket.get("format") != 1 or ticket.get("transport") != "ftps_chunks_v1"
                or ticket.get("sha256") != expected or type(count) is not int or not 2 <= count <= 8
                or not isinstance(sizes, list) or len(sizes) != count
                or any(type(n) is not int or n <= 0 or n > 67108864 for n in sizes)
                or sum(sizes) != archive.stat().st_size or sum(sizes) > 268435456):
            raise RuntimeError("Invalid local FTPS chunk ticket")
        chunk_fields = {"transport": "ftps_chunks_v1", "chunk_count": count, "chunk_sizes": sizes}
    result = signed_post(backend + "/template-unzip.php", token, {
        "action": "unpack", **common, "sha256": expected, **epoch_fields, **chunk_fields,
    }, 180)
    if (result.get("host") != client_host or result.get("target") != ftp_target
            or result.get("sha256") != expected or result.get("files_activated", 0) < 2):
        raise RuntimeError("Unzip response did not match the uploaded deployment package")
    print("SIGNED_UNZIP_SUCCESS: target=%s files=%s" % (ftp_target, result["files_activated"]))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("::error::Signed unzip failed: %s" % exc, file=sys.stderr)
        sys.exit(1)
