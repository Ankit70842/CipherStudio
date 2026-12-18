"""Five-second parented raster cutout test. Cached Pillow, NumPy and FFmpeg only."""
from pathlib import Path
import io, json, math, subprocess, time, zipfile
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg

ROOT=Path(__file__).resolve().parent
PARTS=ROOT/'assets'/'parts'
W,H,FPS=540,960,24

def prepare():
    atlas=Image.open(ROOT/'assets'/'cipher-parts-atlas.png').convert('RGBA')
    xs=[round(atlas.width*i/4) for i in range(5)]; ys=[round(atlas.height*v/1293) for v in [0,342,657,979,1293]]
    names=['head','eyes_neutral','eyes_happy','eyes_surprised','torso','upper_R','forearm_R','hand_R','upper_L','forearm_L','hand_L','hand_point','thigh_R','shin_R','shoe_R','pelvis']
    for i,name in enumerate(names):
        col,row=i%4,i//4
        part=atlas.crop((xs[col],ys[row],xs[col+1],ys[row+1]))
        bbox=part.getchannel('A').point(lambda v:255 if v>24 else 0).getbbox()
        if not bbox: raise ValueError('Empty atlas cell '+name)
        part.crop(bbox).save(PARTS/(name+'.png'))
    for name in ['thigh','shin','shoe']:
        ImageOps.mirror(Image.open(PARTS/(name+'_R.png'))).save(PARTS/(name+'_L.png'))
    corrected=ROOT/'assets'/'torso-corrected.png'
    if corrected.exists():
        im=Image.open(corrected).convert('RGBA'); im.crop(im.getchannel('A').getbbox()).save(PARTS/'torso.png')

def mat(x=0,y=0,deg=0):
    a=math.radians(deg);c,s=math.cos(a),math.sin(a)
    return np.array([[c,-s,x],[s,c,y],[0,0,1]],float)

def ease(v):
    v=max(0,min(1,v));return v*v*(3-2*v)

def pulse(t,a,b,c,d): return ease((t-a)/(b-a))*(1-ease((t-c)/(d-c)))

# Artwork dimensions, anchors, hierarchy. Positions are measured in stage pixels.
SPECS={
 'pelvis':('root',105,65,(.5,.22),(0,0)),
 'thigh_R':('root',43,111,(.5,.09),(-26,25)),
 'thigh_L':('root',43,111,(.5,.09),(26,25)),
 'shin_R':('thigh_R',33,95,(.5,.08),(-4,94)),
 'shin_L':('thigh_L',33,95,(.5,.08),(4,94)),
 'shoe_R':('shin_R',55,44,(.5,.24),(0,82)),
 'shoe_L':('shin_L',55,44,(.5,.24),(0,82)),
 'torso':('root',108,139,(.5,.94),(0,-3)),
 'upper_R':('torso',48,94,(.556,.17),(-45,-113)),
 'upper_L':('torso',48,94,(.426,.17),(45,-113)),
 'forearm_R':('upper_R',30,77,(.565,.10),(-12.192,68.62)),
 'forearm_L':('upper_L',30,77,(.429,.10),(13.008,68.62)),
 'hand_R':('forearm_R',28,37,(.464,.10),(-4.38,61.6)),
 'hand_L':('forearm_L',28,37,(.555,.10),(4.08,61.6)),
 'head':('torso',157,173,(.5,.94),(0,-127)),
}
ORDER=['thigh_R','thigh_L','shin_R','shin_L','shoe_R','shoe_L','pelvis','upper_R','upper_L','forearm_R','forearm_L','hand_R','hand_L','torso','head','eyes']
POINT_HAND={'size':(55,31),'anchor':(.10,.51),'rotation':90}

def hand_weight(t):return float(1.20<=t<4.0)

def pose(t):
    p=pulse(t,.65,1.8,3.25,4.55)
    rot={'torso':-1.1*math.sin(t*2.1)-2.0*p,'head':4.0*p+1.0*math.sin(t*2.1+.6),
         'upper_R':-5+math.sin(t*2.1+.8),'forearm_R':5-math.sin(t*2.1),
         'upper_L':5-80*p+math.sin(t*2.1), 'forearm_L':-5-17*p,
         'hand_R':4.1,'hand_L':-3.8,'thigh_R':0,'thigh_L':0,'shin_R':0,'shin_L':0,'shoe_R':0,'shoe_L':0,'pelvis':0}
    transforms={'root':mat(223+1.0*math.sin(t*2.1),624+1.6*math.sin(t*2.1))}
    def resolve(name):
        if name in transforms:return transforms[name]
        parent,_,_,_,xy=SPECS[name]
        transforms[name]=resolve(parent)@mat(*xy,rot.get(name,0))
        return transforms[name]
    for name in SPECS:resolve(name)
    transforms['eyes']=transforms['head']@mat(2+3*p,-63)
    blink=1-.96*pulse(t,.35,.42,.47,.55)
    blink*=1-.96*pulse(t,3.75,3.82,3.87,3.96)
    return transforms,p,blink

def font(size,bold=False):return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf',size)

def background():
    yy,xx=np.mgrid[0:H,0:W];v=np.clip(1-np.hypot((xx-270)/700,(yy-450)/1000),0,1)
    a=np.zeros((H,W,4),dtype=np.uint8)
    for c,base in enumerate((222,232,239)):a[:,:,c]=np.minimum(255,base+v*16).astype(np.uint8)
    a[:,:,3]=255
    im=Image.fromarray(a);d=ImageDraw.Draw(im)
    d.text((38,42),'C I P H E R',font=font(17,True),fill='#122336')
    d.text((38,74),'SIMPLIFIED CHARACTER / 03',font=font(11),fill='#567080')
    d.text((38,130),'A little curiosity.',font=font(32,True),fill='#142637')
    d.text((38,169),'A clear point.',font=font(32,True),fill='#142637')
    d.line((38,228,502,228),fill='#b8ceda',width=1)
    d.ellipse((144,834,310,854),fill='#c6d4de')
    d.line((38,883,502,883),fill='#b8ceda',width=1)
    d.text((38,902),'IDLE / REACT / POINT',font=font(11),fill='#567080')
    return im

class Scene:
    def __init__(self):
        self.base=background(); self.art={}
        for name,(_,w,h,_,_) in SPECS.items():self.art[name]=Image.open(PARTS/(name+'.png')).resize((w,h),Image.Resampling.LANCZOS)
        for name in ['neutral','happy','surprised']:
            self.art['eyes_'+name]=Image.open(PARTS/('eyes_'+name+'.png')).resize((92,28),Image.Resampling.LANCZOS)
        self.art['hand_point']=Image.open(PARTS/'hand_point.png').resize(POINT_HAND['size'],Image.Resampling.LANCZOS)

    def layers(self,t):
        transforms,p,blink=pose(t); result=[]
        weight=hand_weight(t)
        for name in [n for original in ORDER for n in ([original,'hand_point'] if original=='hand_L' else [original])]:
            opacity=1.0
            if name=='eyes':
                expression='surprised' if .8<t<1.22 else 'happy' if 2.4<t<3.15 else 'neutral'
                art=self.art['eyes_'+expression];anchor=(.5,.5)
                tr=transforms[name]@np.diag([1,blink,1])
            elif name=='hand_point':
                art=self.art[name];anchor=POINT_HAND['anchor'];tr=transforms['hand_L']@mat(deg=POINT_HAND['rotation']);opacity=weight
            else:
                art=self.art[name];anchor=SPECS[name][3];tr=transforms[name]
                if name=='hand_L':opacity=1-weight
            if opacity<.001:continue
            tr=tr@mat(-anchor[0]*art.width,-anchor[1]*art.height)
            corners=tr@np.array([[0,art.width,art.width,0],[0,0,art.height,art.height],[1,1,1,1]])
            x0=max(0,math.floor(corners[0].min())-2);y0=max(0,math.floor(corners[1].min())-2)
            x1=min(W,math.ceil(corners[0].max())+2);y1=min(H,math.ceil(corners[1].max())+2)
            inv=np.linalg.inv(mat(-x0,-y0)@tr)
            piece=art.transform((x1-x0,y1-y0),Image.Transform.AFFINE,tuple(inv[:2,:].flat),Image.Resampling.BICUBIC)
            if opacity<.999:piece.putalpha(piece.getchannel('A').point(lambda a:round(a*opacity)))
            layer=Image.new('RGBA',(W,H));layer.paste(piece,(x0,y0))
            result.append((name,layer))
        return result

    def frame(self,t):
        im=self.base.copy();d=ImageDraw.Draw(im)
        p=pulse(t,.65,1.8,3.25,4.55)
        if p>.05:
            r=12+4*p; x,y=456,489
            d.ellipse((x-r,y-r,x+r,y+r),fill='#23dbe8',outline='#0b7d99',width=2)
            d.arc((x-23,y-23,x+23,y+23),-100,160,fill='#7aa9b8',width=1)
        for _,layer in self.layers(t):im.alpha_composite(layer)
        d=ImageDraw.Draw(im)
        label='IDLE / BLINK' if t<.7 else 'NOTICE / ANTICIPATE' if t<1.5 else 'POINT / HOLD' if t<3.25 else 'RETURN / SETTLE'
        d.text((38,251),label,font=font(12,True),fill='#22778c')
        d.line((38,941,38+464*t/5,941),fill='#0b9fb5',width=3)
        return im.convert('RGB')

def save_ora(scene):
    # Actual independent RGBA layers, plus companion hierarchy in rig.json.
    root=ET.Element('image',w=str(W),h=str(H),name='Cipher neutral cutout');stack=ET.SubElement(root,'stack')
    with zipfile.ZipFile(ROOT/'assets'/'cipher-layered.ora','w') as z:
        z.writestr('mimetype','image/openraster',compress_type=zipfile.ZIP_STORED)
        for i,(name,layer) in enumerate(reversed(scene.layers(0))):
            src=f'data/layer{i:02d}.png';buf=io.BytesIO();layer.save(buf,format='PNG');z.writestr(src,buf.getvalue())
            ET.SubElement(stack,'layer',name=name,src=src,opacity='1.0',visibility='visible',x='0',y='0',**{'composite-op':'svg:src-over'})
        z.writestr('stack.xml',ET.tostring(root))
        merged=Image.new('RGBA',(W,H))
        for _,layer in scene.layers(0):merged.alpha_composite(layer)
        buf=io.BytesIO();merged.save(buf,format='PNG');z.writestr('mergedimage.png',buf.getvalue())
    (ROOT/'assets'/'rig.json').write_text(json.dumps({'canvas':[W,H],'fps':FPS,'duration':5,'hierarchy':SPECS,'draw_order':ORDER,'pointing_hand':POINT_HAND,'units':'pixels; positive y downward','provenance':'Unchanged simplified v2 artwork; pivots measured on visible limb silhouettes. Opposite leg parts mirrored. Not extracted original source layers.'},indent=2))
    animation=[]
    for i in range(120):
        transforms,p,blink=pose(i/FPS)
        animation.append({'frame':i+1,'world':{n:tr.tolist() for n,tr in transforms.items()},'blink':blink,'hand_point_weight':hand_weight(i/FPS)})
    (ROOT/'assets'/'animation.json').write_text(json.dumps(animation))

def render():
    prepare();scene=Scene();save_ora(scene)
    review=ROOT/'review';review.mkdir(exist_ok=True)
    # A bounded short proof: no model inference, no installation, no background polling.
    out=review/'cipher-motion-test-v3.mp4'
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-preset','ultrafast','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',str(out)]
    start=time.monotonic()
    with (review/'encode.log').open('wb') as log:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            for i in range(5*FPS):
                if time.monotonic()-start>45:raise TimeoutError('Short proof exceeded 45-second budget')
                proc.stdin.write(scene.frame(i/FPS).tobytes())
            proc.stdin.close();proc.wait(timeout=10)
            if proc.returncode:raise RuntimeError('Encoder failed; see encode.log')
        finally:
            if proc.poll() is None:proc.kill()
    contact=Image.new('RGB',(W*4,H),'#ffffff')
    for i,t in enumerate([0,1.1,2.35,4.7]):
        im=scene.frame(t);im.save(review/f'frame-{i}.png');contact.paste(im,(i*W,0))
    contact.resize((1080,480)).save(review/'contact-sheet.jpg',quality=94)
    frames=[scene.frame(i/12).resize((270,480)) for i in range(60)]
    frames[0].save(review/'motion-review.gif',save_all=True,append_images=frames[1:],duration=83,loop=0)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-i',str(out),'-f','null','-'],check=True,timeout=12,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    (review/'status.json').write_text(json.dumps({'state':'rendered_awaiting_visual_review','file':str(out),'elapsed_seconds':round(time.monotonic()-start,2),'frames':120,'audio':False,'creative_approval':False},indent=2))
    print(str(out))

if __name__=='__main__':render()
