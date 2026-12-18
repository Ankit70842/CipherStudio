import ast,copy,json,shutil,tempfile,unittest
from pathlib import Path
import factory
from proposals import digest

class FactoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.old=factory.ROOT,factory.HERE,factory.DATA
        root=Path(self.temp.name);pack=root/'pack';pack.mkdir();data=root/'data';data.mkdir()
        daily=root/'automation/daily';daily.mkdir(parents=True)
        original=factory.ROOT/'second-explainer/astronaut-ball-recoil';target=root/'second-explainer/astronaut-ball-recoil';target.mkdir(parents=True)
        for n in ('helpers.py','support.py','voice.py','worker.py'):shutil.copy2(original/n,target/n)
        for n in ('template_scene.py','template_motion.py'):shutil.copy2(factory.HERE/n,pack/n)
        (pack/'template-status.json').write_text(json.dumps({'cart-inertia':{'commissioned':True}}))
        shutil.copy2(factory.ROOT/'automation/daily/settings.json', daily/'settings.json')
        factory.ROOT,factory.HERE,factory.DATA=root,pack,data
        self.addCleanup(self.restore)
        self.p={'id':'b'*32,'topic_id':'fixture-cart','question':'Why does the ball move?','mechanism':'cart-inertia','source':'https://example.com/','facts':['fixture'],'bounds':['fixture'],'beats':[{'id':n,'text':'A moving object keeps moving until a force changes its motion.'} for n in ('hook','outcome','contact','forces','mass','release','coast','finish')],'approved':True,'approval_origin':'human_local_form','target_date':(factory.datetime.now(factory.timezone(factory.timedelta(hours=5,minutes=30))).date()+factory.timedelta(days=1)).isoformat(),'target_slot':'01'}
        self.p['content_sha256']=digest(self.p)
    def restore(self):factory.ROOT,factory.HERE,factory.DATA=self.old
    def test_materialized_job_is_syntax_valid_and_hash_bound(self):
        record=factory.materialize(self.p)
        self.assertEqual(record['state'],'prepared');self.assertEqual(record['approved_script_sha256'],self.p['content_sha256'])
        production=Path(record['worker']).parent
        for name in ('worker.py','scene.py','voice.py','support.py','motion.py','helpers.py'):ast.parse((production/name).read_text())
        self.assertIn('binding.json',(production/'worker.py').read_text());self.assertFalse((production/'work/v1/launch.json').exists())
    def test_long_slot_rejected_before_any_materialization(self):
        self.p['target_slot']='02'
        with self.assertRaises(ValueError):factory.materialize(self.p)
        self.assertFalse((factory.ROOT/'automation/daily/runs').exists())
    def test_new_third_slot_materializes_short_only(self):
        self.p['target_slot']='03';r=factory.materialize(self.p)
        self.assertEqual(r['slot'],'03');self.assertEqual(r['format'],'short')
        self.assertFalse((Path(r['worker']).parent/'work/v1/launch.json').exists())

    def test_missing_human_approval_blocks(self):
        self.p['approved']=False
        with self.assertRaises(ValueError):factory.materialize(self.p)
    def test_changed_script_blocks(self):
        self.p['beats'][0]['text']='Changed script'
        with self.assertRaises(ValueError):factory.materialize(self.p)
    def test_unsupported_mechanism_blocks(self):
        self.p['mechanism']='unimplemented';self.p['content_sha256']=digest(self.p)
        with self.assertRaises(ValueError):factory.materialize(self.p)
    def test_duplicate_slot_blocks(self):
        factory.materialize(self.p)
        with self.assertRaises(ValueError):factory.materialize(self.p)

if __name__=='__main__':unittest.main()
