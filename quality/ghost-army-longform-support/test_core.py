import unittest,sys,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'long-form/ghost-army'))
import motion as m
from speech_tokens import join_exact_compounds,critical_numbers_present
RIG=json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
class CoreTests(unittest.TestCase):
    def test_contact_and_ground(self):
        r=m.review(RIG);self.assertEqual(r['errors'],[]);self.assertEqual(r['max_support_slide_px'],0)
    def test_grasp_precedes_prop_motion(self):
        for i in range(241):
            s=m.lift_state(i/240)
            if s['lift']>0:self.assertEqual(s['grasp'],1)
        self.assertEqual(m.lift_state(0)['lift'],0);self.assertAlmostEqual(m.lift_state(1)['lift'],.8)
    def test_lift_lower_continuity(self):
        self.assertEqual(m.lift_state(1)['lift'],m.lift_state(0,True)['lift']);self.assertEqual(m.lift_state(1,True)['lift'],0)
        for i in range(241):
            for role in ('left','right'):
                tr,_,_,_=m.pose(i/240,RIG,role,'lift')
                self.assertTrue(all(math.isfinite(x) for p,a,s in tr.values() for x in (*p,a,s)))
    def test_exact_year_alias(self):
        words=[dict(text='1944.',start=1,end=2)];out,audit=join_exact_compounds(words,'nineteen forty-four.')
        self.assertEqual([w['text'] for w in out],['nineteen','forty-four']);self.assertEqual(out[-1]['end'],2);self.assertTrue(audit)
    def test_wrong_year_and_omission_not_accepted(self):
        words=[dict(text='1945.',start=1,end=2)];out,audit=join_exact_compounds(words,'nineteen forty-four.')
        self.assertEqual(out,words);self.assertFalse(audit)
        words=[dict(text='nineteen',start=1,end=2)];out,audit=join_exact_compounds(words,'nineteen forty-four.')
        self.assertEqual(out,words);self.assertFalse(audit)
    def test_exact_number_and_compound(self):
        words=[dict(text='23rd',start=0,end=1)];out,audit=join_exact_compounds(words,'twenty-third Headquarters')
        self.assertEqual(out[0]['text'],'twenty-third')
        words=[dict(text='air',start=0,end=.2),dict(text='time',start=.2,end=.5)];out,audit=join_exact_compounds(words,'airtime')
        self.assertEqual(out[0]['text'],'airtime')
    def test_wrong_year_cannot_hide_in_high_similarity(self):
        words=[dict(text='nineteen',start=0,end=.4),dict(text='forty-five',start=.4,end=1)]
        self.assertEqual(critical_numbers_present(words,'in nineteen forty-four'),{'1944':False})
if __name__=='__main__':unittest.main()
