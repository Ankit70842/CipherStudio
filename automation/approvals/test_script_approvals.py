import hashlib,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import script_approvals as a
class ExactApprovalTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Path(self.t.name)/'registry.json';self.patch=patch.object(a,'REGISTRY',self.p);self.patch.start();self.addCleanup(self.patch.stop)
  self.record=dict(id='fixture',title='Title',format='short',approved=True,approval_origin='human_chat',owner_statement='Approve all four',script_sha256=hashlib.sha256(b'Exact words.').hexdigest(),production_ready=False)
  self.save()
 def save(self):self.p.write_text(json.dumps({'schema':'cipher-human-script-approvals-1','scripts':{'fixture':self.record}}))
 def test_exact_approval_is_script_only(self):
  r=a.approved_record('Title','short','Exact words.');self.assertEqual(r['id'],'fixture');self.assertFalse(r['production_ready'])
 def test_changed_text_title_or_format_is_unapproved(self):
  for args in [('Title','short','Changed words.'),('Other','short','Exact words.'),('Title','longform','Exact words.')]:self.assertIsNone(a.approved_record(*args))
 def test_model_or_missing_human_approval_rejected(self):
  for key,value in [('approval_origin','model'),('approved',False),('owner_statement','')]:
   old=self.record[key];self.record[key]=value;self.save();self.assertIsNone(a.approved_record('Title','short','Exact words.'));self.record[key]=old
 def test_bad_registry_fails_closed(self):
  self.p.write_text('{bad');self.assertIsNone(a.approved_record('Title','short','Exact words.'))
 def test_missing_registry_fails_closed(self):
  self.p.unlink();self.assertIsNone(a.approved_record('Title','short','Exact words.'))
if __name__=='__main__':unittest.main()
