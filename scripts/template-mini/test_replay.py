from pathlib import Path
import base64
import json
import os
import subprocess
import tempfile
import unittest

import replay as r


def encoded(value):
    return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).decode().rstrip("=")


def page(kind="post", fragment="old", heading="Heading"):
    mark = dict(version=1, page_id=51, slug="page", sources=[
        dict(table="sample", kind=kind, ids=[23])], unsupported=False)
    block = encoded(dict(version=1, page_id=51, table="sample", index=1, kind=kind))
    return (f"<h1>{heading}</h1><!--esc-mini-page:v1:{encoded(mark)}-->"
            f"<!--esc-mini-block:start:v1:{block}--><p>{fragment}</p>"
            f"<!--esc-mini-block:end:v1:{block}-->").encode()


class Mini(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root = Path(self.t.name)
        self.baseline = self.root / "baseline"
        self.evidence = self.root / "evidence"
        self.path = "page/index.html"
        self.snapshot = {"schema": 1, "site": "template-staging", "incomplete": False,
                         "events": [{"id":23,"type":"post","action":"modify","revision":"b"*32}]}
        self.proof = dict(schema=1, site="template-staging", source_sha="a"*40, renderer_source_sha="a"*40,
                          **dict.fromkeys(r.PROOF, True))
        self.write(self.baseline / self.path, page())
        self.write(self.evidence / "before" / self.path, page())
        self.write(self.evidence / "after" / self.path, page(fragment="new"))
        self.proof["pages"] = {self.path: r.mini.sha256(page())}
        self.seal()

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def seal(self):
        self.proof["snapshot_sha256"] = r.mini.sha256(json.dumps(self.snapshot, sort_keys=True, separators=(",", ":")).encode())

    def stage(self):
        return r.stage(self.baseline, self.evidence, self.proof, self.snapshot)

    def test_selective_post_html(self):
        self.assertEqual(self.stage(), ("POST_MINI", {self.path: page(fragment="new")}))
        self.assertEqual((self.baseline / self.path).read_bytes(), page())

    def test_skip_only_after_conclusive_parity_and_no_changes(self):
        self.snapshot["events"][0]["id"] = 24
        self.seal()
        self.write(self.evidence / "after" / self.path, page())
        self.assertEqual(self.stage(), ("SKIP", {}))

    def test_full_if_outside_fragment_changes(self):
        self.write(self.evidence / "after" / self.path, page(fragment="new", heading="different"))
        with self.assertRaisesRegex(ValueError, "outside"):
            self.stage()

    def test_full_on_stale_snapshot_and_missing_route(self):
        self.snapshot["events"][0]["revision"] = "c"*32
        with self.assertRaisesRegex(ValueError, "snapshot drift"):
            self.stage()
        self.seal()
        self.write(self.baseline / "unknown.html", b"<h1>another route</h1>")
        with self.assertRaisesRegex(ValueError, "unmapped"):
            self.stage()

    def test_standalone_needs_exact_explicit_attestation(self):
        data = b"<h1>Error page</h1>"
        for root in (self.baseline, self.evidence/"before", self.evidence/"after"):
            self.write(root/"404.html", data)
        self.proof["pages"]["404.html"] = r.mini.sha256(data)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.stage()
        self.proof["independent_html"] = {"404.html": {
            "sha256": r.mini.sha256(data), "independent_of": ["post","product"]}}
        self.assertEqual(self.stage(), ("POST_MINI", {self.path: page(fragment="new")}))
        self.write(self.evidence/"after"/"404.html", b"<h1>CMS result changed</h1>")
        with self.assertRaisesRegex(ValueError, "standalone HTML changed"):
            self.stage()

    def test_full_on_partial_source_proof_and_structural_change(self):
        self.proof["no_unmapped_cms_consumers"] = False
        with self.assertRaisesRegex(ValueError, "missing same-source"):
            self.stage()
        self.proof["no_unmapped_cms_consumers"] = True
        self.snapshot["events"][0]["action"] = "del"
        self.seal()
        with self.assertRaisesRegex(ValueError, "structural"):
            self.stage()

    def test_product_coherent_overlay_and_url_fallback(self):
        self.write(self.baseline / self.path, page("product"))
        self.write(self.evidence / "before" / self.path, page("product"))
        self.write(self.evidence / "after" / self.path, page("product", "new"))
        self.proof["pages"][self.path] = r.mini.sha256(page("product"))
        self.snapshot["events"][0]["type"] = "product"
        self.seal()
        old = b'[{"_id":"23","slug":{"vi":"product"},"itemPrice":{"vi":"1"}}]'
        new = b'[{"_id":"23","slug":{"vi":"product"},"itemPrice":{"vi":"2"}}]'
        self.proof["catalog_sha256"] = r.mini.sha256(old)
        self.write(self.baseline / r.DATA, old)
        self.write(self.evidence / "before" / r.DATA, old)
        self.write(self.evidence / "after" / r.DATA, new)
        self.assertEqual(self.stage(), ("PRODUCT_MINI", {self.path: page("product", "new"), r.DATA:new}))
        self.write(self.evidence / "after" / r.DATA, new.replace(b'"product"', b'"another"'))
        with self.assertRaisesRegex(ValueError, "product route"):
            self.stage()

    def test_renderer_receipt_parity(self):
        items = [dict(pageId=51, lang="vi", table="sample", index=1, role=role,
                      htmlBase64=base64.b64encode(f"<p>{body}</p>".encode()).decode())
                 for role, body in (("baseline", "old"), ("updated", "new"))]
        def evidence():
            raw = json.dumps(dict(version=2, items=items)).encode()
            self.write(self.evidence / "fragments.json", raw)
            self.proof["fragment_sha256"] = r.mini.sha256(raw)
        evidence()
        self.proof["page_languages"] = {self.path: "vi"}
        self.assertEqual(self.stage(), ("POST_MINI", {self.path: page(fragment="new")}))
        items[0]["htmlBase64"] = base64.b64encode(b"<p>wrong renderer</p>").decode()
        evidence()
        with self.assertRaisesRegex(ValueError, "parity"):
            self.stage()

    def test_cli_default_off_and_separate_output(self):
        output = self.root / "overlay"
        paths = [self.baseline, self.evidence, self.root/"proof.json", self.root/"snapshot.json", output]
        for spec, obj in zip(paths[2:4], (self.proof,self.snapshot)):
            spec.write_text(json.dumps(obj))
        argv = ["python3", str(Path(r.__file__))] + [
            value for key, path in zip(("baseline", "evidence", "proof", "snapshot", "output"), paths)
            for value in ("--" + key, str(path))]
        off = subprocess.run(argv, env={**os.environ,"TEMPLATE_MINI_STAGING":"0"}, capture_output=True)
        self.assertEqual(off.returncode, 2)
        self.assertFalse(output.exists())
        on = subprocess.run(argv, env={**os.environ,"TEMPLATE_MINI_STAGING":"1"}, capture_output=True)
        self.assertEqual(on.returncode, 0, on.stdout)
        self.assertEqual((output / self.path).read_bytes(), page(fragment="new"))
        self.assertEqual((self.baseline / self.path).read_bytes(), page())


if __name__ == "__main__":
    unittest.main()
