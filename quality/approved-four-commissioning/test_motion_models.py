"""Independent physical invariants, no Blender/model/render or production calls."""
import math,unittest
from motion_models import stop_state,rotation_stop_initial

class PhysicsTests(unittest.TestCase):
 def test_impulse_matches_momentum_change_for_both_durations(self):
  for duration in (1.,2.,3.7):
   n=2000;dt=duration/n
   impulse=sum((stop_state(i*dt,duration,3,2)['force']+stop_state((i+1)*dt,duration,3,2)['force'])*dt/2 for i in range(n))
   self.assertAlmostEqual(impulse,-6,places=5)
 def test_velocity_and_force_are_derivatives_of_position(self):
  h=1e-5
  for t in (.2,.7,1.4):
   before,now,after=[stop_state(x,2,3,2) for x in (t-h,t,t+h)]
   self.assertAlmostEqual((after['x']-before['x'])/(2*h),now['velocity'],places=7)
   self.assertAlmostEqual(2*(after['velocity']-before['velocity'])/(2*h),now['force'],places=7)
 def test_longer_stop_preserves_momentum_change_and_reduces_mean_force(self):
  a=stop_state(1,1,3,2);b=stop_state(2,2,3,2)
  self.assertEqual(a['velocity'],b['velocity']);self.assertEqual(a['velocity'],0)
  self.assertAlmostEqual(a['average_stopping_force']/b['average_stopping_force'],2)
  self.assertGreater(b['x'],a['x']);self.assertEqual(a['force'],0)
 def test_initial_inertia_is_tangential_and_gravity_retained(self):
  for latitude in (-90,-45,0,45,90):
   s=rotation_stop_initial(latitude);self.assertEqual(s['free_velocity_after'],s['ground_velocity_before']);self.assertEqual(s['ground_velocity_after'],(0,0,0))
   self.assertAlmostEqual(sum(a*b for a,b in zip(s['position'],s['free_velocity_after'])),0)
   self.assertAlmostEqual(math.sqrt(sum(x*x for x in s['gravity'])),1)
  self.assertLess(math.dist(rotation_stop_initial(90)['free_velocity_after'],(0,0,0)),1e-12)
  self.assertGreater(math.dist(rotation_stop_initial(0)['free_velocity_after'],(0,0,0)),math.dist(rotation_stop_initial(45)['free_velocity_after'],(0,0,0)))
 def test_invalid_parameters_fail_closed(self):
  for value in (0,-1,float('inf'),float('nan'),True):
   with self.subTest(value=value),self.assertRaises(ValueError):stop_state(.5,value)
  with self.assertRaises(ValueError):rotation_stop_initial(91)
if __name__=='__main__':unittest.main()
