import copy,json,math,unittest
from pathlib import Path
import template_motion as motion
from template_checks import validate
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
class Checks(unittest.TestCase):
 def setUp(self):self.rig=json.loads((ROOT/'approved-v3/assets/rig.json').read_text());self.times=[i/96*2 for i in range(97)]
 def test_both_fixed_trajectories_pass(self):
  for kind in ('cart-inertia','cart-force'):self.assertEqual(validate(motion,self.rig,kind,self.times)['result'],'ok')
 def test_broken_arm_blocks(self):
  original=motion.actor
  def bad(*a):
   pose,head,angle=original(*a);xy,r,s=pose['hand_L'];pose['hand_L']=((xy[0]+1,xy[1]),r,s);return pose,head,angle
  with patch.object(motion,'actor',bad),self.assertRaises(ValueError):validate(motion,self.rig,'cart-inertia',[.5])
 def test_nonfinite_blocks(self):
  original=motion.state
  def bad(*a):
   d=original(*a);d['carts'][0]['x']=float('nan');return d
  with patch.object(motion,'state',bad),self.assertRaises(ValueError):validate(motion,self.rig,'cart-inertia',[.5])
 def test_ball_horizontal_force_blocks(self):
  original=motion.state
  def bad(*a):
   d=original(*a);x,y,z=d['ball'];d['ball']=(x+.02,y,z);return d
  with patch.object(motion,'state',bad),self.assertRaises(ValueError):validate(motion,self.rig,'cart-inertia',[.5])
 def test_force_after_release_blocks(self):
  original=motion.state
  def bad(*a):
   d=original(*a);d['force']=True;return d
  with patch.object(motion,'state',bad),self.assertRaises(ValueError):validate(motion,self.rig,'cart-force',[1.])
 def test_unsupported_scene_blocks(self):
  with self.assertRaises(ValueError):validate(motion,self.rig,'unknown',[.5])
if __name__=='__main__':unittest.main()
