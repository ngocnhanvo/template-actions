"""Offline regression tests for the push-driven GitHub Actions dispatch bridge."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

import importlib.util
SPEC = importlib.util.spec_from_file_location(
    "dispatch_bridge",
    Path(__file__).with_name("dispatch-bridge.py")
)
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)
BridgeError = bridge.BridgeError
execute = bridge.execute
new_request_from_push = bridge.new_request_from_push
valid_request = bridge.valid_request

PHP = {
    "action": "workflow_dispatch",
    "source_sha": "dddddddddddddddddddddddddddddddddddddddd",
    "reason": "Deploy bounded product log paging to WordPress production",
    "request_id": "20261113T010000Z-php-product-paging",
    "workflow": bridge.CONFIG["php"]["workflow"],
    "ref": bridge.CONFIG["php"]["ref"],
    "inputs": bridge.CONFIG["php"]["inputs"],
}
ASTRO = {
    "action": "repository_dispatch",
    "source_sha": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
    "reason": "Deploy signed Astro build after the PHP pagination release",
    "request_id": "20261113T020000Z-astro-product-paging",
    "event_type": bridge.CONFIG["astro"]["event_type"],
    "client_payload": bridge.CONFIG["astro"]["client_payload"],
}
BEFORE = "a" * 40
AFTER = "b" * 40


class FakeGitHub:
    def __init__(self, source_sha, event):
        self.source_sha, self.event = source_sha, event
        self.posts = []
        self.round = 0
        self.status = "success"
        self.active = False

    def source_head(self, _repo, _branch="master"):
        return self.source_sha

    def runs(self, _workflow):
        self.round += 1
        if self.active:
            return [{"id": 9, "status": "in_progress", "event": self.event}]
        if self.round == 1:
            return []
        return [{
            "id": 42, "event": self.event,
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "html_url": "https://github.com/example/actions/runs/42",
        }]

    def post(self, doc):
        self.posts.append(doc["action"])

    def run(self, _id):
        return {
            "id": 42, "status": "completed", "conclusion": self.status,
            "html_url": "https://github.com/example/actions/runs/42",
        }

    def run_jobs(self, _id):
        return [{"name": "signed build", "conclusion": "success"}]


class BridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_enabled = bridge.CONFIG["enabled"]
        bridge.CONFIG["enabled"] = True

    @classmethod
    def tearDownClass(cls):
        bridge.CONFIG["enabled"] = cls.old_enabled

    def test_site_host_matches_valid_https_env(self):
        self.assertEqual(bridge.configured_client_host(
            'WC_URL_CLIENT="https://demo.example.com/"\n'), "demo.example.com")
        for text in ("", "WC_URL_CLIENT=http://demo.example.com",
                     "WC_URL_CLIENT=https://example.com/path",
                     "WC_URL_CLIENT=https://a.example\nWC_URL_CLIENT=https://b.example"):
            with self.assertRaises(BridgeError):
                bridge.configured_client_host(text)

    def test_template_sample_or_explicit_test_origin(self):
        self.assertIs(type(self.old_enabled), bool)
        if bridge.CONFIG["actions_repo"] == "ngocnhanvo/template-actions":
            # Template clones ship disabled. An operator-approved temporary release
            # against the actual restored Template site must name only that site.
            host = bridge.CONFIG["astro"]["client_payload"]["site_domain"]
            if self.old_enabled:
                self.assertEqual(host, "template.thegioihosting.io.vn")
            else:
                self.assertEqual(host, "template.example.invalid")

    def test_php_contract(self):
        self.assertEqual(valid_request(PHP), PHP)
        for override in [
            {"inputs": {"confirm": "NO"}},
            {"ref": "master"},
            {"workflow": "malicious.yml"},
            {"source_sha": "000"},
            {"reason": ""},
            {"extra": "not allowed"}
        ]:
            with self.subTest(override=override), self.assertRaises(BridgeError):
                valid_request({**PHP, **override})

    def test_astro_contract(self):
        self.assertEqual(valid_request(ASTRO), ASTRO)
        for override in [
            {"event_type": "wrong"},
            {"client_payload": {"site_domain": "other.example"}},
            {"client_payload": {"site_domain": "template.example.invalid", "extra": 1}},
        ]:
            with self.subTest(override=override), self.assertRaises(BridgeError):
                valid_request({**ASTRO, **override})

    def test_real_added_request_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            name = "dispatch-requests/" + PHP["request_id"] + ".json"
            path = Path(tmp) / name
            path.parent.mkdir()
            path.write_text(json.dumps(PHP))
            doc = new_request_from_push(BEFORE, AFTER, "1",
                git=lambda _: "A\t" + name + "\n", root=Path(tmp))
            self.assertEqual(doc, PHP)

    def test_no_request_when_only_bridge_code_changes(self):
        self.assertIsNone(new_request_from_push(BEFORE, AFTER, "1",
            git=lambda _: "M\tscripts/dispatch-bridge.py\n"))

    def test_disallow_modified_or_multiple_files_and_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            name = "dispatch-requests/" + PHP["request_id"] + ".json"
            path = Path(tmp) / name
            path.parent.mkdir()
            path.write_text(json.dumps(PHP))
            for changed in ["M\t" + name + "\n",
                            "A\t" + name + "\nM\tREADME.md\n",
                            "D\t" + name + "\n"]:
                with self.subTest(changed=changed), self.assertRaises(BridgeError):
                    new_request_from_push(BEFORE, AFTER, "1", git=lambda _: changed,
                                          root=Path(tmp))
            with self.assertRaises(BridgeError):
                new_request_from_push(BEFORE, AFTER, "2",
                                      git=lambda _: "A\t" + name + "\n",
                                      root=Path(tmp))

    def test_complete_php_and_astro_bridge_run(self):
        for doc, event in [(PHP, "workflow_dispatch"), (ASTRO, "repository_dispatch")]:
            with self.subTest(event=event):
                gh = FakeGitHub(doc["source_sha"], event)
                result = execute(doc, gh, sleeper=lambda _: None)
                self.assertEqual(gh.posts, [doc["action"]])
                self.assertEqual(result["run_id"], 42)
                self.assertEqual(result["status"], "TARGET_RUN_SUCCESS_NOT_LIVE_QA")

    def test_wrong_source_sha_refuses_post(self):
        gh = FakeGitHub("c" * 40, "workflow_dispatch")
        with self.assertRaisesRegex(BridgeError, "Source master changed"):
            execute(PHP, gh)
        self.assertEqual(gh.posts, [])

    def test_active_workflow_refuses_post(self):
        gh = FakeGitHub(PHP["source_sha"], "workflow_dispatch")
        gh.active = True
        with self.assertRaisesRegex(BridgeError, "already active"):
            execute(PHP, gh)
        self.assertEqual(gh.posts, [])

    def test_failed_target_run_is_not_success(self):
        gh = FakeGitHub(PHP["source_sha"], "workflow_dispatch")
        gh.status = "failure"
        with self.assertRaisesRegex(BridgeError, "ended failure"):
            execute(PHP, gh, sleeper=lambda _: None)
        self.assertEqual(gh.posts, ["workflow_dispatch"])


if __name__ == "__main__":
    unittest.main()
