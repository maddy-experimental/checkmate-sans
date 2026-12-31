"""Prints the card that lies on the board when the page opens, the way sheet.py prints the score sheet.

python scene/card.py OUTDIR      card.png is the paper and the ink, card_deep.png how deep the type bit into it
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE, OUT = Path(__file__).parent, Path(sys.argv[1])
W,H=3200,2160; rng=np.random.default_rng(11)
face=lambda s,n: ImageFont.truetype(str(HERE / f'assets/OldStandard-{s}.ttf'),n)
def noise(size):
    n=Image.fromarray((rng.random((H//size+2,W//size+2))*255).astype('uint8')).resize((W,H),Image.BICUBIC)
    return np.asarray(n,np.float32)/255-.5
fine,mid,wide=noise(3),noise(24),noise(420)
fibre=Image.new('L',(W,H),0); d=ImageDraw.Draw(fibre)
for _ in range(2600):
    x,y,t,l=rng.uniform(0,W),rng.uniform(0,H),rng.uniform(0,6.28),rng.uniform(14,60)
    d.line([(x,y),(x+l*np.cos(t),y+l*np.sin(t)),(x+1.8*l*np.cos(t+.5),y+1.8*l*np.sin(t+.5))],fill=int(rng.uniform(40,150)),width=2)
fibre=np.asarray(fibre.filter(ImageFilter.GaussianBlur(1)),np.float32)/255
base=fine*7+mid*6+wide*16-fibre*9
edge=np.minimum.reduce([*np.meshgrid(np.minimum(np.arange(W),W-1-np.arange(W)),np.minimum(np.arange(H),H-1-np.arange(H)))]).astype(np.float32)
base-=10*np.exp(-edge/26)*(.7+1.2*mid)                         # handled edges
paper=np.stack([233+base,222+base*1.05,196+base*1.25],-1)
ink=Image.new('L',(W,H),0); d=ImageDraw.Draw(ink)
put=lambda y,t,f,b=0:d.text((W//2,y),t,font=f,fill=255,anchor='ms',stroke_width=b)
put(660,'Everything you’re',face('Bold',282)); put(985,'about to see is a font',face('Bold',282))
put(1290,'(the board, the pieces and the',face('Regular',172),1); put(1500,'rules are all encoded in 1 font file)',face('Regular',172),1)
f=face('Italic',186); put(1840,'Click to play',f,1); h=d.textlength('Click to play',f)/2; d.line((W/2-h,1890,W/2+h,1890),fill=255,width=7)
d.rectangle((120,120,W-120,H-120),outline=255,width=12); d.rectangle((152,152,W-152,H-152),outline=235,width=4)
wear=noise(6)+.5; patch=noise(300)+.5
soft=np.asarray(ink.filter(ImageFilter.GaussianBlur(1.6)),np.float32)/255
a=np.clip(soft*(.70+.35*wear+.22*patch),0,.95)[...,None]
im=paper*(1-a)+np.array((30,25,23))*a
Image.fromarray(np.clip(im,0,255).astype('uint8')).save(OUT / 'card.png')
bite=np.asarray(ink.filter(ImageFilter.GaussianBlur(4)),np.float32)/255
Image.fromarray(np.clip(165+fine*38+mid*44-fibre*20-bite*95,0,255).astype('uint8')).save(OUT / 'card_deep.png')
