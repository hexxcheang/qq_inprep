import numpy as np, sys
from PIL import Image, ImageFilter, ImageDraw, ImageEnhance
S='/tmp/claude-0/s/814896332847/scratchpad/'
W,H=1800,1400
def background():
    y,x=np.mgrid[0:H,0:W].astype(np.float32)
    r=np.sqrt(((x-W*0.5)/(W*0.62))**2+((y-H*0.44)/(H*0.62))**2)
    t=np.clip(r,0,1)**1.6
    c0=np.array([255,255,255],np.float32); c1=np.array([234,234,238],np.float32)
    img=c0*(1-t[...,None])+c1*t[...,None]
    return Image.fromarray(img.round().astype(np.uint8)).convert('RGBA')
def fit(im,bw,bh):
    s=min(bw/im.width,bh/im.height)
    return im.resize((max(1,int(im.width*s)),max(1,int(im.height*s))),Image.LANCZOS)
def product_stage(cut, fw=0.74, fh=0.70, cy=0.47, out=None):
    bg=background()
    p=fit(cut,W*fw,H*fh)
    p=p.filter(ImageFilter.UnsharpMask(radius=2,percent=50,threshold=1))
    x=(W-p.width)//2; y=int(H*cy-p.height/2)
    # contact shadow
    sh=Image.new('L',(W,H),0); d=ImageDraw.Draw(sh)
    ew=p.width*0.78; eh=max(28,H*0.045); by=y+p.height-eh*0.35
    d.ellipse((W/2-ew/2,by,W/2+ew/2,by+eh),fill=120)
    sh=sh.filter(ImageFilter.GaussianBlur(28))
    dark=Image.new('RGBA',(W,H),(40,30,25,0)); dark.putalpha(sh)
    bg.alpha_composite(dark)
    bg.alpha_composite(p,(x,y))
    bg.convert('RGB').save(out,quality=92)
def photo_stage(ph, fw=0.86, fh=0.86, out=None, radius_frac=0.025):
    bg=background()
    p=fit(ph.convert('RGB'),W*fw,H*fh).convert('RGBA')
    r=int(min(p.size)*radius_frac)
    m=Image.new('L',p.size,0); ImageDraw.Draw(m).rounded_rectangle((0,0,p.width-1,p.height-1),r,fill=255)
    p.putalpha(m)
    x=(W-p.width)//2; y=(H-p.height)//2-int(H*0.01)
    sh=Image.new('L',(W,H),0); sh.paste(m.point(lambda v:int(v*0.45)),(x,y+22))
    sh=sh.filter(ImageFilter.GaussianBlur(30))
    dark=Image.new('RGBA',(W,H),(30,25,20,0)); dark.putalpha(sh)
    bg.alpha_composite(dark); bg.alpha_composite(p,(x,y))
    bg.convert('RGB').save(out,quality=92)
if __name__=='__main__':
    import os; os.makedirs(S+'stage',exist_ok=True)
    src=sys.argv[1]  # x4 or x8
    for k,fw,fh in [('grand',0.6,0.70),('2nd',0.70,0.62),('3rd',0.68,0.58),('4th',0.6,0.62),('5th',0.72,0.55),('6th',0.62,0.64),('8th',0.5,0.62)]:
        product_stage(Image.open(S+f'cut/{k}_{src}.png'),fw,fh,out=S+f'stage/{k}.jpg')
    photo_stage(Image.open(S+'photos/gold.png'),out=S+'stage/1st.jpg')
    photo_stage(Image.open(S+'photos/cert.png'),fw=0.88,fh=0.84,out=S+'stage/7th.jpg')
    photo_stage(Image.open(S+'photos/ear.png'),out=S+'stage/9th.jpg')
