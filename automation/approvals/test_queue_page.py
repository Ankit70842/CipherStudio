"""Real bounded loopback route tests; temp data, no task/model/production calls."""
import http.client,json,tempfile,threading,unittest,urllib.parse
from pathlib import Path
from unittest.mock import patch
import server as app
import content_queue as cq
class QueuePageTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);data=self.root/'data';data.mkdir();daily=self.root/'automation/daily';daily.mkdir(parents=True)
  settings={'max_videos_per_day':2,'minimum_upload_gap_hours':6,'upload_windows':{'01':{'start':'05:00','end':'11:00'},'02':{'start':'17:00','end':'21:00'}}};(daily/'settings.json').write_text(json.dumps(settings))
  self.patches=[patch.object(app,'ROOT',self.root),patch.object(app,'DATA',data),patch.object(cq,'QUEUE_FILE',self.root/'queue.json')]
  for p in self.patches:p.start();self.addCleanup(p.stop)
  self.http=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);self.port=self.http.server_address[1];self.pp=patch.object(app,'PORT',self.port);self.pp.start();self.addCleanup(self.pp.stop);threading.Thread(target=self.http.serve_forever,daemon=True).start();self.addCleanup(self.close)
 def close(self):self.http.shutdown();self.http.server_close()
 def request(self,path='/',data=None,headers=None):
  c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3);h=headers or {};body=urllib.parse.urlencode(data) if data is not None else None
  c.request('POST' if data is not None else 'GET',path,body,h);r=c.getresponse();out=(r.status,r.read().decode());c.close();return out
 def fields(self):
  d={'token':app.TOKEN}
  for i in range(10):d[f'rows[{i}][format]']='short' if i%2==0 else 'longform';d[f'rows[{i}][topic]']='';d[f'rows[{i}][script]']=''
  return d
 def test_get_page_real_available_slots(self):
  code,page=self.request();self.assertEqual(code,200);self.assertIn('Next 10',page);self.assertNotIn('Script JSON',page)
 def test_queue_body_read_once_plain_script(self):
  d=self.fields();d['rows[1][topic]']='History';d['rows[1][script]']='Plain long-form narration, no JSON required.';self.assertEqual(self.request('/queue',d)[0],303);row=cq.get_rows()[1];self.assertEqual(row['state'],'awaiting_approval');self.assertFalse(row['approved']);self.assertFalse((self.root/'automation/daily/runs').exists())
 def test_csrf_rejected(self):
  d=self.fields();d['token']='bad';self.assertEqual(self.request('/queue',d)[0],400);self.assertFalse(cq.QUEUE_FILE.exists())
 def test_extra_queue_rows_rejected(self):
  d=self.fields();d['rows[10][format]']='short';self.assertEqual(self.request('/queue',d)[0],400);self.assertFalse(cq.QUEUE_FILE.exists())
 def test_origin_rejected(self):self.assertEqual(self.request('/queue',self.fields(),{'Origin':'https://evil.invalid'})[0],400)
 def test_host_rejected(self):self.assertEqual(self.request('/queue',self.fields(),{'Host':'evil.invalid'})[0],400)
 def test_topic_only_requests_draft_not_generation(self):
  d=self.fields();d['rows[0][topic]']='Cart';d['rows[0][request_local_draft]']='on';self.assertEqual(self.request('/queue',d)[0],303);r=cq.get_rows()[0];self.assertEqual(r['state'],'awaiting_script');self.assertTrue(r['request_local_draft']);self.assertFalse(r['approved'])
 def test_oversized_request_rejected(self):
  c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
  try:
   c.putrequest('POST','/queue');c.putheader('Content-Length','270000');c.endheaders();r=c.getresponse();self.assertEqual(r.status,400);r.read()
  finally:c.close()
if __name__=='__main__':unittest.main()
