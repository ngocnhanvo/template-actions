import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
spec = importlib.util.spec_from_file_location("freshness", Path(__file__).parents[1]/"scripts/template-epoch-cache.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Freshness(unittest.TestCase):
    def test_epoch_changes_only(self):
        with tempfile.TemporaryDirectory() as folder:
            capture, stamp = Path(folder)/"current.json", Path(folder)/"cache.json"
            base = dict(supported=True, epoch="a"*32, host="template.example", target="/site", ftps_chunks_v1=True)
            capture.write_text(json.dumps(base))
            self.assertTrue(module.needs_refresh(capture, stamp))
            stamp.write_text(json.dumps({**base, "ftps_chunks_v1": False}))
            self.assertFalse(module.needs_refresh(capture, stamp))
            for changed in ({"epoch":"b"*32}, {"host":"different.example"}, {"target":"/elsewhere"}):
                capture.write_text(json.dumps({**base, **changed}))
                self.assertTrue(module.needs_refresh(capture, stamp))
            capture.write_text(json.dumps({**base, "epoch": None}))
            self.assertFalse(module.needs_refresh(capture, stamp))
            capture.write_text(json.dumps({**base, "epoch": "broken"}))
            with self.assertRaises(ValueError):
                module.needs_refresh(capture, stamp)

if __name__=="__main__":
    unittest.main()
