import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'second-explainer/moon-football-short'))
from speech_tokens import join_exact_compounds
def words(*tokens):return [dict(text=t,start=i*.2,end=(i+1)*.2) for i,t in enumerate(tokens)]
class TokenTests(unittest.TestCase):
    def test_exact_compound_keeps_full_timing(self):
        result,audit=join_exact_compounds(words('more','air','time.'),'more airtime.')
        self.assertEqual([w['text'] for w in result],['more','airtime'])
        self.assertAlmostEqual(result[-1]['end'],.6);self.assertEqual(len(audit),1)
    def test_omission_never_filled(self):
        result,audit=join_exact_compounds(words('more','air'),'more airtime.')
        self.assertEqual([w['text'] for w in result],['more','air']);self.assertFalse(audit)
    def test_unexpected_words_not_repaired(self):
        original=words('more','our','time');result,audit=join_exact_compounds(original,'more airtime.')
        self.assertEqual(result,original);self.assertFalse(audit)
    def test_long_pause_not_joined(self):
        original=words('air','time');original[1].update(start=1,end=1.2)
        result,audit=join_exact_compounds(original,'airtime')
        self.assertEqual(result,original);self.assertFalse(audit)
if __name__=='__main__':unittest.main()
