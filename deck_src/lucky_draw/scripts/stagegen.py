import sys
from PIL import Image
S='/tmp/claude-0/s/814896332847/scratchpad/'
for k in sys.argv[1:]:
    im=Image.open(S+f'gen/{k}.png').convert('RGB')
    w,h=im.size; th=int(w*2/3)
    if th<=h: im=im.crop((0,(h-th)//2,w,(h-th)//2+th))
    else:
        tw=int(h*1.5); im=im.crop(((w-tw)//2,0,(w-tw)//2+tw,h))
    im.resize((2400,1600),Image.LANCZOS).save(S+f'stage2/{k}.jpg',quality=94)
    print(k,'ok')
