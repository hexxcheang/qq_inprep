import numpy as np, sys, os
from PIL import Image, ImageFilter, ImageDraw
S='/tmp/claude-0/s/814896332847/scratchpad/'
W,H=2400,1600
os.makedirs(S+'stage2',exist_ok=True)
def background():
    y,x=np.mgrid[0:H,0:W].astype(np.float32)
    r=np.sqrt(((x-W*0.5)/(W*0.62))**2+((y-H*0.44)/(H*0.66))**2)
    t=np.clip(r,0,1)**1.6
    c0=np.array([255,255,255],np.float32); c1=np.array([232,232,236],np.float32)
    return Image.fromarray((c0*(1-t[...,None])+c1*t[...,None]).round().astype(np.uint8)).convert('RGBA')
def photo_stage(ph, fw, fh, out, radius_frac=0.022):
    bg=background()
    s=min(W*fw/ph.width,H*fh/ph.height)
    p=ph.convert('RGB').resize((int(ph.width*s),int(ph.height*s)),Image.LANCZOS)
    if s<1: p=p.filter(ImageFilter.UnsharpMask(radius=1.2,percent=40,threshold=2))
    p=p.convert('RGBA')
    r=int(min(p.size)*radius_frac)
    m=Image.new('L',p.size,0); ImageDraw.Draw(m).rounded_rectangle((0,0,p.width-1,p.height-1),r,fill=255)
    p.putalpha(m)
    x=(W-p.width)//2; y=(H-p.height)//2-int(H*0.01)
    sh=Image.new('L',(W,H),0); sh.paste(m.point(lambda v:int(v*0.45)),(x,y+26))
    sh=sh.filter(ImageFilter.GaussianBlur(34))
    d=Image.new('RGBA',(W,H),(30,25,20,0)); d.putalpha(sh)
    bg.alpha_composite(d); bg.alpha_composite(p,(x,y))
    bg.convert('RGB').save(out,quality=94)
    print(out, p.size, 'scale', round(s,2))
photo_stage(Image.open(S+'photos/gold.png'),0.9,0.9,S+'stage2/1st.jpg')
photo_stage(Image.open(S+'photos/cert.png'),0.9,0.88,S+'stage2/7th.jpg')
photo_stage(Image.open(S+'photos/ear.png'),0.9,0.9,S+'stage2/9th.jpg')
