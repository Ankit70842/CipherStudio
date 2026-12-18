"""Human approval and tampering gates, isolated temp data and loopback server."""
import copy,hashlib,http.client,json,tempfile,threading,unittest,urllib.parse
from pathlib import Path
from datetime import datetime,timedelta
import server as app

class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.old=(app.ROOT,app.DATA,app.PORT)
        app.ROOT=Path(self.temp.name);app.DATA=app.ROOT/'data';app.DATA.mkdir()
        settings_dir=app.ROOT/'automation/daily';settings_dir.mkdir(parents=True);(settings_dir/'settings.json').write_text((self.old[0]/'automation/daily/settings.json').read_text())
        beats=[{'id':name,'text':'A moving object keeps moving until a force changes its motion.'} for name in app.validate.__globals__['IDS']]
        self.d={'id':'a'*32,'topic_id':'fixture','question':'What happens?','mechanism':'fixture','source':'https://example.com/','facts':['fixture'],'bounds':['fixture'],'beats':beats,'state':'awaiting_owner_approval'}
        self.d['content_sha256']=app.digest(self.d);app.save(app.DATA/('a'*32+'.json'),self.d)
        self.http=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);app.PORT=self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever,daemon=True).start();self.addCleanup(self.close)
    def close(self):self.http.shutdown();self.http.server_close();app.ROOT,app.DATA,app.PORT=self.old
    def post(self,**changes):
        body={'token':app.TOKEN,'id':'a'*32,'hash':self.d['content_sha256'],'script':'\n\n'.join(x['text'] for x in self.d['beats']),'date':(app.datetime.now(app.IST).date()+timedelta(days=1)).isoformat(),'slot':'01','decision':'approve'};body.update(changes)
        conn=http.client.HTTPConnection('127.0.0.1',app.PORT);conn.request('POST','/decision',urllib.parse.urlencode(body),{'Content-Type':'application/x-www-form-urlencoded'});r=conn.getresponse();code=r.status;r.read();conn.close();return code
    def test_real_approval_hash_and_no_automatic_generation(self):
        self.assertEqual(self.post(),303);d=json.loads((app.DATA/('a'*32+'.json')).read_text());self.assertTrue(d['approved']);self.assertEqual(d['content_sha256'],app.digest(d));self.assertFalse((app.ROOT/'automation/daily/runs').exists())
    def test_missing_token_cannot_approve(self):self.assertEqual(self.post(token=''),400)
    def test_changed_hash_cannot_approve(self):self.assertEqual(self.post(hash='changed'),400)
    def test_replay_cannot_approve_twice(self):self.assertEqual(self.post(),303);self.assertEqual(self.post(),400)
    def test_expired_date_cannot_approve(self):self.assertEqual(self.post(date=(app.datetime.now(app.IST).date()-timedelta(days=1)).isoformat()),400)
    def test_reject_does_not_approve(self):
        self.assertEqual(self.post(decision='reject'),303);self.assertFalse(json.loads((app.DATA/('a'*32+'.json')).read_text())['approved'])

if __name__=='__main__':unittest.main()
