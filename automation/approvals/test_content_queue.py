"""Isolated intake validation; no model, approval or generation."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import content_queue as cq
class ContentQueueTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'queue.json';self.patch=patch.object(cq,'QUEUE_FILE',self.path);self.patch.start();self.addCleanup(self.patch.stop)
 def test_blank_view_writes_nothing(self):
  r=cq.get_rows();self.assertEqual(len(r),10);self.assertEqual(sum(x['format']=='short' for x in r),5);self.assertFalse(self.path.exists())
 def test_plain_long_script_no_json_or_eight_beat_rule(self):
  rows=[dict(format='longform',topic='A history topic',script='A plain sentence.\n\nAnother paragraph.',request_local_draft=False)]
  cq.submit_queue({'rows':rows});r=cq.get_rows()[0];self.assertEqual(r['state'],'awaiting_approval');self.assertFalse(r['approved']);self.assertIn('plain sentence',r['script'])
 def test_draft_request_is_not_generated_or_approved(self):
  cq.submit_queue({'rows':[dict(format='short',topic='Ball',script='',request_local_draft=True)]});r=cq.get_rows()[0];self.assertEqual(r['state'],'awaiting_script');self.assertEqual(r['script'],'');self.assertFalse(r['approved'])
 def test_forged_approval_rejected(self):
  for extra in ({'approved':True},{'state':'approved'}):
   with self.subTest(extra=extra),self.assertRaises(ValueError):cq.submit_queue({'rows':[dict(format='short',topic='T',script='S',**extra)]})
  self.assertFalse(self.path.exists())
 def test_row_shape_rejected_before_get(self):
  for value in [None,42,[],['bad']]:
   with self.subTest(value=value),self.assertRaises(ValueError):cq.submit_queue({'rows':[value]})
 def test_counts_and_lengths(self):
  for rows in [[dict(format='short')]*11,[dict(format='short')]*6,[dict(format='bad')],[dict(format='short',topic='x'*161)],[dict(format='short',topic='T',script='x'*20001)]]:
   with self.subTest(rows=len(rows)),self.assertRaises(ValueError):cq.submit_queue({'rows':rows})
 def test_markup_escaped(self):
  cq.submit_queue({'rows':[dict(format='short',topic='<script>alert(1)</script>',script='<img src=x>')]});html=cq.render_queue_form(cq.get_rows())+cq.render_queue_html(cq.get_rows());self.assertNotIn('<script>',html);self.assertNotIn('<img src=x>',html);self.assertIn('&lt;script&gt;',html)
 def test_corrupt_file_fails_closed(self):
  self.path.write_text('{bad')
  with self.assertRaises(ValueError):cq.get_rows()
if __name__=='__main__':unittest.main()
