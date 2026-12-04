import sys
from PIL import Image, ImageDraw, ImageFilter
S='/tmp/claude-0/s/814896332847/scratchpad/'
src=sys.argv[1]
W,H=3000,int(3000*0.17)
canvas=Image.new('RGBA',(W,H),(0,0,0,0))
items=[('grand',0.95),('1st',0.95),('2nd',0.62),('3rd',0.55),('4th',0.8),('5th',0.45),('6th',0.85),('8th',0.85)]
cw=W/len(items)
for n,(k,hf) in enumerate(items):
    if k=='1st':
        im=Image.open(S+'photos/gold.png').convert('RGBA')
        m=Image.new('L',im.size,0); ImageDraw.Draw(m).rounded_rectangle((0,0,im.width-1,im.height-1),40,fill=255); im.putalpha(m)
    else: im=Image.open(S+f'cut/{k}_{src}.png')
    s=min(cw*0.82/im.width, H*0.80*hf/im.height); im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
    x=int(n*cw+(cw-im.width)/2); y=int(H*0.86-im.height)
    sh=Image.new('L',(W,H),0); ew=im.width*0.8
    ImageDraw.Draw(sh).ellipse((x+im.width/2-ew/2,H*0.86-12,x+im.width/2+ew/2,H*0.86+14),fill=110)
    sh=sh.filter(ImageFilter.GaussianBlur(10))
    d=Image.new('RGBA',(W,H),(40,30,25,0)); d.putalpha(sh)
    canvas.alpha_composite(d); canvas.alpha_composite(im,(x,y))
canvas.save(S+'stage/cover_strip.png')
