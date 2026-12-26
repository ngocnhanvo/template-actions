#!/usr/bin/env python3
import importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from zipfile import ZipFile
from urllib.error import HTTPError
from io import BytesIO
SCRIPT=Path(__file__).resolve().parents[1]/'scripts/template-remote-unzip.py'
SPEC=importlib.util.spec_from_file_location('unzip',SCRIPT);unzip=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(unzip)
ENV={'ENV_FILE':'WC_URL_CLIENT=https://example.test\nWC_URL=https://admin.example.test','ASTRO_FTP_TARGET':'/domains/example.test/public_html/','SOURCE_REPO_PAT':'x'*40,'ZIP_PATH':'source/test.zip','TEMPLATE_PRODUCTION_SOURCE':'master','TEMPLATE_DEPLOY_COMMIT':'a'*40}
class Epoch(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.cwd=os.getcwd();os.chdir(self.tmp.name);Path('source').mkdir()
  self.env=mock.patch.dict(os.environ,ENV,clear=True);self.env.start()
  with ZipFile('source/test.zip','w') as z:
   z.writestr('server/entry.mjs','')
   z.writestr('client/index.html','')
   z.writestr('client/data/template-live-mounts.json','{}')
   z.writestr('template-staging-build.json',json.dumps({'commit':'a'*40,'branch':'master','target':'example.test'}))
 def tearDown(self):
  self.env.stop();os.chdir(self.cwd);self.tmp.cleanup()
 def verify(self,response):
  with mock.patch.object(sys,'argv',[str(SCRIPT),'verify']),mock.patch.object(unzip,'request',return_value=unzip.READY),mock.patch.object(unzip,'signed_post',return_value=response):
   unzip.main()
 def receipt(self,payload):
  return {'ok':True,'protocol':2,'host':'example.test','target':ENV['ASTRO_FTP_TARGET'],'sha256':payload['sha256'],'files_activated':2}
 def test_capture_prebuild_epoch_sent_in_signed_unpack(self):
  self.verify({'ok':True,'protocol':2,'host':'example.test','target':ENV['ASTRO_FTP_TARGET'],'live_epoch':'f'*32})
  calls=[]
  def unpack(endpoint,key,payload,timeout):
   calls.append(payload);return self.receipt(payload)
  with mock.patch.object(sys,'argv',[str(SCRIPT),'unpack']),mock.patch.object(unzip,'signed_post',side_effect=unpack):
   unzip.main()
  self.assertEqual(calls[0]['live_epoch'],'f'*32)
 def test_legacy_receiver_cannot_activate_live_artifact(self):
  self.verify({'ok':True,'protocol':2,'host':'example.test','target':ENV['ASTRO_FTP_TARGET']})
  with mock.patch.object(sys,'argv',[str(SCRIPT),'unpack']),mock.patch.object(unzip,'signed_post') as signed:
   with self.assertRaisesRegex(RuntimeError,'upgraded signed receiver'):unzip.main()
   signed.assert_not_called()
 def test_bad_epoch_fails_preflight(self):
  with self.assertRaisesRegex(RuntimeError,'Malformed'):
   self.verify({'ok':True,'protocol':2,'host':'example.test','target':ENV['ASTRO_FTP_TARGET'],'live_epoch':'invalid'})
 def test_http_406_explicit_nonfallback(self):
  with mock.patch.object(unzip.OPENER,'open',side_effect=HTTPError('https://admin.example.test',406,'Not Acceptable',{},BytesIO(b'blocked'))):
   with self.assertRaisesRegex(RuntimeError,'ModSecurity'):unzip.request('https://admin.example.test')
 def test_parallel_ticket_is_signed_only_after_capability(self):
  import hashlib
  response={'ok':True,'protocol':2,'host':'example.test','target':ENV['ASTRO_FTP_TARGET'],'live_epoch':'f'*32,'ftps_chunks_v1':True}
  self.verify(response)
  raw=Path('source/test.zip').read_bytes()
  count=len(raw)//4
  ticket={'format':1,'transport':'ftps_chunks_v1','sha256':hashlib.sha256(raw).hexdigest(),'chunk_count':4,'chunk_sizes':[count,count,count,len(raw)-3*count]}
  Path('source/.template-ftps-chunks.json').write_text(json.dumps(ticket))
  with mock.patch.object(sys,'argv',[str(SCRIPT),'unpack']),mock.patch.object(unzip,'signed_post',side_effect=lambda endpoint,key,payload,timeout:self.receipt(payload)) as signed:
   unzip.main()
   self.assertEqual(signed.call_args.args[2]['transport'],'ftps_chunks_v1')
   self.assertEqual(signed.call_args.args[2]['chunk_sizes'],ticket['chunk_sizes'])
  self.verify({**response,'ftps_chunks_v1':False})
  with mock.patch.object(sys,'argv',[str(SCRIPT),'unpack']),mock.patch.object(unzip,'signed_post') as signed:
   with self.assertRaisesRegex(RuntimeError,'requires signed receiver support'):unzip.main()
   signed.assert_not_called()
if __name__=='__main__':unittest.main()
