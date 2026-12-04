import cv2, numpy as np, sys
M='/tmp/claude-0/s/814896332847/scratchpad/src/unpacked/ppt/media/'
def quad_from_mask(mask):
    cs,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    c=max(cs,key=cv2.contourArea)
    hull=cv2.convexHull(c)
    for eps in np.linspace(0.005,0.1,60):
        ap=cv2.approxPolyDP(hull,eps*cv2.arcLength(hull,True),True)
        if len(ap)==4: return ap.reshape(4,2), cv2.contourArea(c)
    return None, cv2.contourArea(c)
def order(p):
    s=p.sum(1); d=np.diff(p,axis=1).ravel()
    return np.array([p[np.argmin(s)],p[np.argmin(d)],p[np.argmax(s)],p[np.argmax(d)]],dtype=np.float32)
res={}
# gold card: bright/saturated card vs dark background
im=cv2.imread(M+'image5.jpeg'); hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
mask=((hsv[...,2]>120)).astype(np.uint8)*255
mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((25,25),np.uint8)); mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((41,41),np.uint8))
q,a=quad_from_mask(mask); res['gold']=order(q); print('gold',res['gold'].tolist(),a)
# earphone booklet: white paper
im=cv2.imread(M+'image4.jpeg'); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
mask=(g>150).astype(np.uint8)*255
mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((25,25),np.uint8)); mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((61,61),np.uint8))
q,a=quad_from_mask(mask); res['ear']=order(q); print('ear',res['ear'].tolist(),a)
# certificate: blue frame lines
im=cv2.imread(M+'image3.jpeg'); b,gg,r=[im[...,i].astype(int) for i in range(3)]
mask=((b-r>60)&(b>120)).astype(np.uint8)*255
# restrict to the paper area roughly
roi=np.zeros_like(mask); roi[int(0.17*2475):int(0.78*2475), int(0.12*3300):int(0.95*3300)]=255
mask&=roi
mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((15,15),np.uint8))
q,a=quad_from_mask(mask); res['cert']=order(q); print('cert',res['cert'].tolist(),a)
np.save('/tmp/claude-0/s/814896332847/scratchpad/corners.npy',res,allow_pickle=True)
for k,f in [('gold','image5.jpeg'),('ear','image4.jpeg'),('cert','image3.jpeg')]:
    im=cv2.imread(M+f); cv2.polylines(im,[res[k].astype(np.int32)],True,(0,255,0),12)
    cv2.imwrite('/tmp/claude-0/s/814896332847/scratchpad/photos/dbg_'+k+'.jpg',cv2.resize(im,(825,619)))
