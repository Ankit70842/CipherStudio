import importlib.util,json,sys,unittest,tempfile,ast
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];SOURCE=ROOT/'automation/approved-topics';sys.path.insert(0,str(SOURCE))
import contract,speech_tokens,numeric
class Contracts(unittest.TestCase):
 def test_all_exact_human_approvals(self):
  for topic in contract.TOPICS:
   r,d=contract.approved(topic);self.assertEqual(r['script_sha256'],d['script_sha256'])
 def test_unknown_topic_rejected(self):
  with self.assertRaises(ValueError):contract.approved('not-approved')
 def test_forged_model_approval_rejected(self):
  original=contract.load
  def wrong(path):
   d=original(path)
   if str(path).endswith('approved-script-registry.json'):d['scripts']['spiderman-train-stop']['approval_origin']='model'
   return d
  with patch.object(contract,'load',side_effect=wrong),self.assertRaises(ValueError):contract.approved('spiderman-train-stop')
 def test_changed_script_rejected(self):
  original=contract.load
  def wrong(path):
   d=original(path)
   if str(path).endswith('spiderman-train-stop.json'):d['narration'][0]='Changed narration'
   return d
  with patch.object(contract,'load',side_effect=wrong),self.assertRaises(ValueError):contract.approved('spiderman-train-stop')
 def test_exact_number_aliases(self):
  w=[dict(text='1896',start=0,end=1),dict(text='45',start=1,end=2)]
  words,audit=speech_tokens.join_exact_compounds(w,'eighteen ninety-six and forty-five minutes')
  checks=speech_tokens.critical_numbers_present(words,'eighteen ninety-six and forty-five minutes');self.assertTrue(all(checks.values()));self.assertTrue(audit)
 def test_wrong_or_missing_number_fails(self):
  for words in ([],[dict(text='1890',start=0,end=1)]):
   expanded,_=speech_tokens.join_exact_compounds(words,'eighteen ninety-six')
   self.assertFalse(all(speech_tokens.critical_numbers_present(expanded,'eighteen ninety-six').values()))
 def test_nine_is_not_ninety(self):
  self.assertFalse(speech_tokens.critical_numbers_present([dict(text='ninety')],'nine')['9'])
 def test_syntax_all_template_files(self):
  for path in SOURCE.glob('*.py'):ast.parse(path.read_text(encoding='utf-8-sig'))
 def test_every_frame_joint_support(self):
  rig=contract.load(ROOT/'approved-v3/assets/rig.json');plan={'shots':[{'start':0,'end':7}]}
  for topic in contract.TOPICS:
   result=numeric.validate(SOURCE,rig,topic,plan);self.assertEqual(result['frames'],168);self.assertEqual(result['result'],'ok')
 def test_broken_joint_rejected(self):
  rig=contract.load(ROOT/'approved-v3/assets/rig.json');rig['hierarchy']['hand_L'][4]=[0,0]
  with self.assertRaises((ValueError,ZeroDivisionError)):numeric.validate(SOURCE,rig,'spiderman-train-stop',{'shots':[{'start':0,'end':1}]})
if __name__=='__main__':unittest.main()
