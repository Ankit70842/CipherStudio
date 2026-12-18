"""Focused physics/contact regressions; no Blender, model or production imports."""
import importlib.util,json,math,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('moon_motion',ROOT/'second-explainer/moon-football-short/motion.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
RIG=json.loads((ROOT/'approved-v3/assets/rig.json').read_text())
class MotionTests(unittest.TestCase):
    def test_matched_launch_and_flight(self):
        for g in (m.G_MOON,m.G_EARTH):
            self.assertAlmostEqual(m.ball_position(0,g)[1],.11,places=8)
            self.assertAlmostEqual(m.ball_position(4/g,g)[1],.11,places=8)
            h=1e-7;x,z=m.ball_position(h,g)
            self.assertAlmostEqual(x/h,8,places=6);self.assertAlmostEqual((z-.11)/h,2,places=5)
        self.assertGreater(m.T_MOON,m.T_EARTH*6)
    def test_grounded_settle(self):
        for g in (m.G_MOON,m.G_EARTH):
            self.assertAlmostEqual(m.ball_world_position(50,g)[1],m.BALL_RADIUS,places=8)
            self.assertEqual(m.ball_world_position(50,g),m.ball_world_position(60,g))
    def test_exact_release_contact(self):
        toe=m.KICKER_X+(m.kicker_foot(0)[0]-m.CENTER+27.5)/100
        self.assertLess(abs(toe-(m.WORLD_X_MIN-m.BALL_RADIUS))*100,1e-5)
        for i in range(73):
            t=i/100;toe=m.KICKER_X+(m.kicker_foot(t)[0]-m.CENTER+27.5)/100
            self.assertLessEqual(toe,m.ball_world_position(t)[0]-m.BALL_RADIUS+1e-8)
    def test_keeper_descent_and_clearance(self):
        self.assertLess(m.keeper_velocity(m.T_MOON),0)
        self.assertGreater(m.keeper_jump_height(m.T_MOON)*m.WORLD_Z_SCALE,2*m.BALL_RADIUS)
        self.assertEqual(m.keeper_jump_height(10),0)
    def test_joint_contact_and_support(self):
        r=m.numeric_review(RIG);self.assertEqual(r['errors'],[])
        self.assertLess(r['max_joint_error_px'],1e-5);self.assertEqual(r['max_support_slide_px'],0)
    def test_whole_actor_jump_and_continuity(self):
        t=m.KEEPER_JUMP_START+.8
        base=m.actor(t,RIG,'keeper',False);air=m.actor(t,RIG,'keeper',True)
        lift=m.keeper_jump_height(t)*m.WORLD_Z_SCALE*100
        for part in ('head','torso','pelvis','shoe_L','shoe_R'):
            self.assertAlmostEqual(base[0][part][0][1]-air[0][part][0][1],lift,places=8)
        for cut in (-.75,-.28,0,.12,.72):self.assertLess(math.dist(m.kicker_foot(cut-1e-7),m.kicker_foot(cut+1e-7)),1e-3)
        for i in range(450):
            tr,_,_,_=m.actor(-1+i/100,RIG)
            self.assertTrue(all(math.isfinite(v) for xy,a,s in tr.values() for v in (*xy,a,s)))
if __name__=='__main__':unittest.main()
