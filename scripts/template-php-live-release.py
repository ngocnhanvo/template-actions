#!/usr/bin/env python3
"""Install explicitly allowlisted reusable TEMPLATE PHP and admin assets via verified FTPS.

One-shot release: input is checked-out template-php/master, target is the validated
TEMPLATE WordPress docroot. STOR temporary + verified readback; old files are renamed
to rollback backups before atomic activation. Never touch Astro/frontend root.
"""
from __future__ import annotations
import ftplib
import hashlib
import io
import os
from pathlib import Path
import re
import secrets
import ssl
from urllib.parse import urlsplit

SOURCE = Path("source-php")
FILES = (
    # Native transport and vault must exist before the manager/public hooks activate.
    "wp-content/mu-plugins/template-ai-native-transport.php",
    "wp-content/mu-plugins/template-ai-vault.php",
    "wp-content/mu-plugins/template-ai-model-manager.php",
    "wp-content/mu-plugins/esc-agent/src/Core/OpenAICompatibleProviderClient.php",
    "wp-content/mu-plugins/template-editorial-ai/config.php",
    "template-image-delta.php",
    "wp-content/mu-plugins/esc-agent/src/Core/PublicChatGuard.php",
    "wp-content/plugins/esc-table/admin/js/esc-column-schema.js",
    "wp-content/plugins/esc-table/includes/esc-column-schema.php",
    "wp-content/plugins/esc-table/includes/esc-mini-dependency-contracts.php",
    "wp-content/plugins/esc-visual-builder/includes/seasonal-scheduler.php",
    "wp-content/plugins/esc-visual-builder/includes/seasonal-settings-ui.php",
    "wp-content/plugins/esc-visual-builder/includes/seasonal-settings.php",
    "wp-content/plugins/esc-visual-builder/includes/section-visibility.php",
    "wp-content/plugins/esc-visual-builder/includes/section-order.php",
    "wp-content/plugins/esc-visual-builder/includes/section-independent.php",
    "wp-content/plugins/esc-visual-builder/includes/site-config.php",
    "wp-content/mu-plugins/esc-agent-admin-history.php",
    "wp-content/mu-plugins/esc-agent/src/Core/RagIndex.php",
    "wp-content/mu-plugins/template-rest-root-index-cache.php",
    "wp-content/mu-plugins/esc-product-media-revisions.php",
    "wp-content/mu-plugins/esc-product-preview-snapshot.php",
    "wp-content/mu-plugins/esc-product-detail-fields.php",
    "wp-content/mu-plugins/esc-agent/src/Core/Agent.php",
    "wp-content/mu-plugins/esc-zz-agent-rag.php",
    "wp-content/mu-plugins/esc-agent/src/Core/ChatEventStream.php",
    "wp-content/mu-plugins/esc-agent/src/Core/ConversationAudit.php",
    "wp-content/mu-plugins/esc-agent/src/Core/KnowledgeAwarePlanner.php",
    "wp-content/mu-plugins/esc-agent/src/Core/LlmProviderConfig.php",
    "wp-content/mu-plugins/esc-agent/src/Core/Planner.php",
    "wp-content/mu-plugins/esc-agent/src/Core/TelemetryPlanner.php",
    "wp-content/mu-plugins/esc-multilingual-admin.php",
    "wp-content/mu-plugins/esc-visual-builder-page-shortcut.php",
    "wp-content/mu-plugins/template-agent-public-settings.php",
    "wp-content/mu-plugins/template-editorial-ai/actions.php",
    "wp-content/mu-plugins/template-editorial-ai/admin.php",
    "wp-content/mu-plugins/esc-ai-connector.php",
    "wp-content/mu-plugins/esc-ai-oauth.php",
    "wp-content/plugins/esc-table/classes/class-import.php",
    "wp-content/plugins/esc-table/models/model-table.php",
    "wp-content/plugins/esc-table/views/view-edit.php",
    "wp-content/plugins/esc-visual-builder/includes/page-fields.php",
    "wp-content/plugins/esc-visual-builder/includes/page-fields-ui.php",
    "wp-content/plugins/esc-visual-builder/includes/change-index.php",
    "wp-content/plugins/esc-visual-builder/includes/item-manager.php",
    "wp-content/plugins/esc-visual-builder/includes/item-section-ui.php",
    "wp-content/plugins/esc-visual-builder/includes/text-editor.php",
    "wp-content/plugins/esc-visual-builder/includes/text-editor-ui.php",
    "wp-content/plugins/esc-visual-builder/includes/image-editor-ui.php",
    "wp-content/plugins/esc-visual-builder/includes/shared-footer.php",
    "wp-content/plugins/esc-visual-builder/includes/shared-footer-media.php",
    "wp-content/plugins/esc-visual-builder/includes/shared-footer-ui.php",
    "wp-content/plugins/esc-visual-builder/includes/shared-footer-media-ui.php",
    "wp-content/themes/vibe-code-theme/inc/tablepress/index.php",
    "wp-content/themes/vibe-code-theme/inc/tablepress/wysiwyg.php",
    "wp-content/themes/vibe-code-theme/mce.css",
    "wp-content/mu-plugins/esc-agent.php",
    "wp-content/plugins/esc-table/controllers/controller-admin_ajax.php",
    "wp-content/plugins/esc-table/esc-table.php",
    "wp-content/plugins/esc-visual-builder/esc-visual-builder.php",
    "wp-content/plugins/github-trigger/vcs-mini-events.php",
    "wp-content/plugins/github-trigger/esc-live-fence.php",
    "wp-content/plugins/github-trigger/esc-live-products.php",
    "wp-content/plugins/github-trigger/esc-live-scope.php",
    "wp-content/plugins/github-trigger/esc-live-setting.php",
    "wp-content/plugins/github-trigger/esc-live-spool.php",
    "wp-content/plugins/github-trigger/esc-live-publish.php",
    "wp-content/plugins/github-trigger/esc-live-worker.php",
    "wp-content/mu-plugins/template-mini/journal.php",
    "wp-content/themes/vibe-code-theme/inc/tablepress/endpoint.php",
    "wp-content/plugins/github-trigger/vcs-hook.php",
    "wp-content/mu-plugins/template-mini.php",
    "template-unzip.php",
    "template-unzip-v2.ready",
    "wp-content/mu-plugins/esc-github-trigger-config.php",
    "wp-content/mu-plugins/esc-seo-files.php",
    "wp-content/mu-plugins/esc-security-hardening.php",
    "wp-content/plugins/github-trigger/vcs-build-trigger.php",
    "wp-content/plugins/github-trigger/vcs-build-trigger.js",
)
raw = os.environ.get("FTP_SERVER", "").strip()
if "://" not in raw:
    raw = "ftp://" + raw
u = urlsplit(raw)
assert u.hostname and u.scheme in ("ftp", "ftps") and u.port in (None,21)
assert not u.username and not u.password and not u.path.strip("/")
assert os.environ.get("FTP_USERNAME") and os.environ.get("FTP_PASSWORD")
env = os.environ.get("ENV_FILE", "")
vals = {}
for line in env.splitlines():
    line = line.strip()
    if line.startswith("export "):
        line=line[7:].strip()
    if line.startswith("WC_URL="):
        vals["WC_URL"]=line.split("=",1)[1].strip().strip("'\"")
base=urlsplit(vals.get("WC_URL",""))
assert base.scheme=="https" and base.hostname and base.port in (None,443) and base.path in ("","/")
assert not base.query and not base.fragment and not base.username and not base.password
root=f"/domains/{base.hostname}/public_html"
for name in FILES:
    assert (SOURCE/name).is_file() and (SOURCE/name).stat().st_size>0, name
assert (SOURCE/"template-unzip-v2.ready").read_text().strip()=="TEMPLATE_ASTRO_UNZIP_PROTOCOL=2"
trigger_php = (SOURCE / "wp-content/plugins/github-trigger/vcs-build-trigger.php").read_text()
assert "VCS_GH_REPO" in trigger_php

ftp=ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=25)
id=secrets.token_hex(8)
processed=[]
def in_dir(directory):
    ftp.cwd(directory)
    actual=ftp.pwd().rstrip("/")
    if actual!=directory.rstrip("/"):
        raise RuntimeError("Remote folder mismatch (abort without write)")
def exists(name):
    ftp.voidcmd("TYPE I")
    try:
        ftp.size(name)
        return True
    except ftplib.error_perm as e:
        if str(e).startswith("550"):
            return False
        raise
def remote_hash(name):
    target=io.BytesIO()
    ftp.retrbinary("RETR "+name,target.write)
    return hashlib.sha256(target.getvalue()).hexdigest()
def delete_if_exists(name):
    if exists(name):
        ftp.delete(name)

try:
    ftp.connect(u.hostname,u.port or 21)
    ftp.auth()
    ftp.login(os.environ["FTP_USERNAME"], os.environ["FTP_PASSWORD"])
    ftp.prot_p()
    in_dir(root)
    for required in ("wp-load.php","wp-admin","wp-content"):
        # wp-load.php must be readable, WordPress dirs navigable.
        if required.endswith(".php"):
            assert exists(required), "TEMPLATE WordPress root not recognized"
        else:
            in_dir(root+"/"+required)
            in_dir(root)
    print("TEMPLATE_PHP_RELEASE tls=PASS identity=PASS wp_docroot=PASS")

    # Existing Template may predate the private source journal directory.
    # Create only that exact source folder, under a verified existing MU root.
    mini_dir=root+"/wp-content/mu-plugins/template-mini"
    try:
        in_dir(mini_dir)
    except ftplib.error_perm as e:
        if not str(e).startswith("550"): raise
        in_dir(root+"/wp-content/mu-plugins")
        ftp.mkd("template-mini")
        in_dir(mini_dir)
    # Fail before touching files if any optional component is not installed.
    for rel in FILES:
        directory=root+"/"+str(Path(rel).parent).replace("\\","/")
        if directory.endswith("/."):directory=root
        in_dir(directory)
    for rel in FILES:
        directory=root+"/"+str(Path(rel).parent).replace("\\","/")
        if directory.endswith("/."):directory=root
        in_dir(directory)
        name=Path(rel).name
        b=(SOURCE/rel).read_bytes()
        digest=hashlib.sha256(b).hexdigest()
        if exists(name) and remote_hash(name)==digest:
            print("TEMPLATE_PHP_RELEASE unchanged="+rel)
            continue
        tmp=f".template-release-{id}-{name}.tmp"
        bak=f".template-release-{id}-{name}.backup"
        assert not exists(tmp) and not exists(bak), "Unexpected release tmp/backup collision"
        entry={"dir":directory,"name":name,"tmp":tmp,"bak":bak,"was_there":False,"activated":False}
        processed.append(entry)
        ftp.storbinary("STOR "+tmp,io.BytesIO(b))
        assert remote_hash(tmp)==digest, "FTP temporary readback differs"
        entry["was_there"]=exists(name)
        if entry["was_there"]:
            ftp.rename(name,bak)
        ftp.rename(tmp,name)
        entry["activated"]=True
        assert remote_hash(name)==digest, "FTP activation hash mismatch"
        print("TEMPLATE_PHP_RELEASE installed="+rel+" sha256_verified=PASS")
    # Only after ALL activated and verified, remove rollback backups.
    for ent in processed:
        in_dir(ent["dir"])
        if ent["was_there"]:
            ftp.delete(ent["bak"])
    print("TEMPLATE_PHP_RELEASE completed=PASS files_checked="+str(len(FILES)))
    print("TEMPLATE_PHP_RELEASE no_astro_build=PASS")
except BaseException as err:
    print("TEMPLATE_PHP_RELEASE FAILED; restoring previous PHP files where possible")
    rollback_ok=True
    for ent in reversed(processed):
        try:
            in_dir(ent["dir"])
            if ent["was_there"] and exists(ent["bak"]):
                delete_if_exists(ent["name"])
                ftp.rename(ent["bak"],ent["name"])
            elif ent["activated"]:
                delete_if_exists(ent["name"])
            delete_if_exists(ent["tmp"])
        except Exception:
            rollback_ok=False
    print("TEMPLATE_PHP_RELEASE rollback="+("PASS" if rollback_ok else "PARTIAL_MANUAL_REVIEW_REQUIRED"))
    print("TEMPLATE_PHP_RELEASE error_class="+type(err).__name__)
    raise SystemExit(1)
finally:
    try:ftp.quit()
    except Exception:ftp.close()
