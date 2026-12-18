"""Fixed reviewed typography over a real encoded scene; no image provider or stock."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import hashlib
COPY={'napoleon-russia-1812':['WINTER','WASN’T FIRST'],'anglo-zanzibar-war-1896':['UNDER','AN HOUR']}
def make(topic,frame,dest):
 if topic not in COPY:raise ValueError('Thumbnail topic not commissioned')
 im=Image.open(frame).convert('RGB').resize((1280,720));draw=ImageDraw.Draw(im)
 draw.rectangle((0,0,580,720),fill='#10232e');font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',68)
 draw.rectangle((580,0,1280,330),fill='#10232e')
 small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',28)
 draw.text((620,90),'1812 • RUSSIA' if topic=='napoleon-russia-1812' else '1896 • ZANZIBAR',font=small,fill='#f3e9c8')
 for i,line in enumerate(COPY[topic]):
  if draw.textlength(line,font=font)>520:raise ValueError('Thumbnail title overflow')
  draw.text((32,200+i*108),line,font=font,fill='#f3e9c8' if i==0 else '#59cee1')
 draw.text((36,645),'CIPHERSTUDIO • ANIMATED HISTORY',font=small,fill='#f3e9c8')
 im.save(dest,quality=94)
 return {'reviewed':True,'path':str(Path(dest).resolve()),'sha256':hashlib.sha256(Path(dest).read_bytes()).hexdigest(),'basis':'Commissioned fixed copy/layout over the actual encoded scene; no archival authenticity claim'}
