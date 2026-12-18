"""Sparse original illustrative engine playback, attached to speaker-truck shots.
No historical recording or battle ambience claims. No random noise/music.
"""
import numpy as np
def build_effects(plan,rate,shape):
    stem=np.zeros(shape,dtype=np.float32);shots={s['id']:s for s in plan['shots']};events=[]
    if 'sound-01' not in shots or 'sound-02' not in shots:return stem,events
    start=shots['sound-01']['start'];end=shots['sound-02']['end'];lo=round(start*rate);hi=min(len(stem),round(end*rate))
    if hi<=lo:return stem,events
    t=np.arange(hi-lo)/rate;duration=len(t)/rate;phase=2*np.pi*(48*t+3*t*t/max(duration,.01))
    a=np.sin(phase)+.35*np.sin(2*phase)+.18*np.sin(3*phase)+.08*np.sin(4*phase)
    a*=.55+.45*np.sin(2*np.pi*13*t)**2
    a*=np.minimum(t/.35,1)*np.minimum((duration-t)/.35,1)
    a*=.012/max(1e-8,float(abs(a).max()));stem[lo:hi]+=a[:,None]
    events.append(dict(start=start,end=end,peak=.012,event='Illustrative engine playback from visible speaker truck',provenance='Original local harmonic/chug synthesis, not archival audio',under_narration=True))
    return stem,events
