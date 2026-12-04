import numpy as np, cv2, sys
from PIL import Image
def cutout(rgb, bg=198.0, lo=4, hi=26):
    a=rgb.astype(np.float32)
    d=np.abs(a-bg).max(2)
    d=cv2.GaussianBlur(d,(0,0),0.8)
    near=(d<hi).astype(np.uint8)
    # connected components of "near-bg" touching the border = background region
    n,lab=cv2.connectedComponents(near,connectivity=4)
    border=set(np.unique(np.concatenate([lab[0],lab[-1],lab[:,0],lab[:,-1]])))-{0}
    bgreg=np.isin(lab,list(border))
    alpha=np.ones_like(d)
    alpha[bgreg]=np.clip((d[bgreg]-lo)/(hi-lo),0,1)
    alpha=cv2.GaussianBlur(alpha,(0,0),0.6)
    alpha[~bgreg]=1
    m=(alpha>0.3).astype(np.uint8)
    n2,lab2,st,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    if n2>1:
        big=st[1:,cv2.CC_STAT_AREA].max()
        keep=np.zeros(n2,bool); keep[1:]=st[1:,cv2.CC_STAT_AREA]>=0.02*big
        good=keep[lab2].astype(np.uint8)
        good=cv2.dilate(good,np.ones((7,7),np.uint8))
        alpha=alpha*good
    A=np.maximum(alpha,1e-3)[...,None]
    F=np.clip((a-(1-A)*bg)/A,0,255)
    F[alpha<0.02]=255
    out=np.dstack([F,alpha*255]).round().astype(np.uint8)
    # trim to bbox
    ys,xs=np.where(alpha>0.05)
    return Image.fromarray(out,'RGBA').crop((xs.min(),ys.min(),xs.max()+1,ys.max()+1))
if __name__=='__main__':
    src,dst=sys.argv[1:3]
    cutout(np.asarray(Image.open(src).convert('RGB'))).save(dst)
