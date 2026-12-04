import cv2, numpy as np
from PIL import Image, ImageEnhance, ImageFilter
S='/tmp/claude-0/s/814896332847/scratchpad/'
M=S+'src/unpacked/ppt/media/'
C=np.load(S+'corners.npy',allow_pickle=True).item()
def warp(img, q, W, H, rot_cw, margin=0.0):
    TL,TR,BR,BL=q
    if rot_cw:  # new TL=old BL, new TR=old TL, new BR=old TR, new BL=old BR
        src=np.array([BL,TL,TR,BR],dtype=np.float32)
    else: src=np.array([TL,TR,BR,BL],dtype=np.float32)
    mx,my=W*margin,H*margin
    dst=np.array([[mx,my],[W+mx,my],[W+mx,H+my],[mx,H+my]],dtype=np.float32)
    Hm=cv2.getPerspectiveTransform(src,dst)
    return cv2.warpPerspective(img,Hm,(int(W+2*mx),int(H+2*my)),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
def enhance(bgr, wb=True, contrast=1.08, sat=1.05, sharp=True):
    a=bgr.astype(np.float32)
    lo=np.percentile(a,0.5,axis=(0,1)); hi=np.percentile(a,99.5,axis=(0,1))
    if wb:
        a=(a-lo)/(hi-lo)*255
    else:
        l,h=lo.min(),hi.max(); a=(a-l)/(h-l)*255
    a=np.clip(a,0,255).astype(np.uint8)
    im=Image.fromarray(cv2.cvtColor(a,cv2.COLOR_BGR2RGB))
    im=ImageEnhance.Contrast(im).enhance(contrast); im=ImageEnhance.Color(im).enhance(sat)
    if sharp: im=im.filter(ImageFilter.UnsharpMask(radius=2,percent=60,threshold=2))
    return im
# gold card: credit-card portrait 54x86
img=cv2.imread(M+'image5.jpeg')
g=warp(img,C['gold'],1400,int(1400*85.6/54),True)
enhance(g,wb=False,contrast=1.06,sat=1.08).save(S+'photos/gold.png')
# earphone booklet
img=cv2.imread(M+'image4.jpeg')
q=C['ear']; w=np.linalg.norm(q[0]-q[3]); h=np.linalg.norm(q[0]-q[1])  # after rotation: new W = old left edge length
e=warp(img,q,int(w),int(h),True)
e=e[:, :int(e.shape[1]*0.725)]
enhance(e,wb=True,contrast=1.1,sat=1.05).save(S+'photos/ear.png')
# certificate frame + margin
img=cv2.imread(M+'image3.jpeg')
W=2200; H=int(W/1.36)
c=warp(img,C['cert'],W,H,False,margin=0.028)
enhance(c,wb=True,contrast=1.05,sat=1.05).save(S+'photos/cert.png')
for k in ['gold','ear','cert']:
    im=Image.open(S+'photos/'+k+'.png'); print(k, im.size)
