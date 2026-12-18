import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import reviewer
from proposals import digest
class ReviewGuards(unittest.TestCase):
 def setUp(self):
  self.p={'topic_id':'fixture','question':'Fixture?','mechanism':'cart-inertia','beats':[{'id':'hook','text':'fixture'}],'source':'https://example.com','facts':['fixture'],'bounds':['fixture'],'approval_origin':'human_local_form','approved':True}
  self.p['content_sha256']=digest(self.p)
  self.run={'state':'rendered','script_approval':'proposal.json','approved_script_sha256':self.p['content_sha256'],'mechanism':'cart-inertia'}
 def blocked(self,values,message):
  with patch.object(reviewer,'load',side_effect=values),patch.object(reviewer,'save') as save:
   with self.assertRaisesRegex(ValueError,message):reviewer.review(Path('fixture-run.json'))
   save.assert_not_called()
 def test_unrendered_never_approves(self):self.blocked([{'state':'prepared'}],'Rendered job')
 def test_missing_human_approval_never_approves(self):
  self.p['approved']=False;self.blocked([self.run,self.p],'human approval')
 def test_changed_script_never_approves(self):
  self.p['beats'][0]['text']='edited';self.blocked([self.run,self.p],'human approval')
 def test_uncommissioned_never_approves(self):
  self.blocked([self.run,self.p,{'cart-inertia':{'commissioned':False}}],'not commissioned')
 def test_changed_native_source_never_approves(self):
  with tempfile.TemporaryDirectory() as t:
   worker=Path(t)/'worker.py';worker.write_text('changed');self.run['worker']=str(worker)
   self.blocked([self.run,self.p,{'cart-inertia':{'commissioned':True,'motion_reviewed':True,'source_sha256':{'worker.py':'0'*64}}}],'source changed')
if __name__=='__main__':unittest.main()
