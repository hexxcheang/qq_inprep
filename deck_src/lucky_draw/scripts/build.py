import os, shutil, subprocess, re, zipfile
from xml.sax.saxutils import escape
S='/tmp/claude-0/s/814896332847/scratchpad/'
SK='/root/.claude/skills/synced/18bec8fb-8f1a-44f0-87f4-ed699bea7023_0eab3d3e-d92d-4783-a922-3e2bd500efe6/pptx/scripts/'
B=S+'build/'
shutil.rmtree(B,ignore_errors=True)
zipfile.ZipFile(S+'src/orig.pptx').extractall(B)
E=914400
def emu(v): return int(round(v*E))
COPPER='9C4726'; DARK='262626'; GREY='595959'; TINT='F8EEE9'; GOLD='D9A441'

PRIZES=[ # key, rank-number text, suffix, title, item name, detail
 ('grand','GRAND',None,'Grand Prize','Apple iPhone 18 Pro','256GB  ·  Silver'),
 ('1st','1','st','1st Prize','Metalor 5g Fine Gold Bar','999.9 fine gold  ·  Metalor Singapore'),
 ('2nd','2','nd','2nd Prize','DJI Flip Fly More Combo','Compact quadcopter with DJI RC 2  ·  Gray'),
 ('3rd','3','rd','3rd Prize','Samsung Galaxy Tab S10 Lite','Wi-Fi  ·  6GB + 128GB  ·  Gray'),
 ('4th','4','th','4th Prize','Garmin Instinct 3 AMOLED GPS Smartwatch','45mm rugged  ·  Black with black band'),
 ('5th','5','th','5th Prize','Meta Glasses Adventurer','Standard Classic Black  ·  Brown lenses'),
 ('6th','6','th','6th Prize','Bose QuietComfort Wireless Headphones','Over-ear active noise cancelling  ·  Moonstone'),
 ('7th','7','th','7th Prize','Free 2027 IEEE &amp; EPS Membership','For new and renewing members'),
 ('8th','8','th','8th Prize','Sudio F5 Portable Speaker','The GOOD-TO-GO speaker  ·  Black'),
 ('9th','9','th','9th Prize','Wireless Bluetooth Earphones','Model X-VIVA  ·  with charging case'),
]
_id=[100]
def nid():
    _id[0]+=1; return _id[0]
def run(t,sz,color,b=False,i=False,base=None,spc=None,font='Arial'):
    a=f' sz="{sz*100}"'+(' b="1"' if b else ' b="0"')+(' i="1"' if i else '')+(f' baseline="{base}"' if base else '')+(f' spc="{spc}"' if spc else '')
    return f'<a:r><a:rPr lang="en-US"{a} dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="{font}"/><a:cs typeface="{font}"/></a:rPr><a:t>{t}</a:t></a:r>'
def para(runs,algn='l',spcAft=0,lnPct=None):
    ln=f'<a:lnSpc><a:spcPct val="{lnPct}"/></a:lnSpc>' if lnPct else ''
    return f'<a:p><a:pPr algn="{algn}">{ln}<a:spcBef><a:spcPts val="0"/></a:spcBef><a:spcAft><a:spcPts val="{spcAft*100}"/></a:spcAft><a:buNone/></a:pPr>{"".join(runs)}</a:p>'
def textbox(name,x,y,w,h,paras,anchor='t',fill=None,geom='rect',adj=None,inset=0.0,autofit=False):
    i=nid()
    fillx=f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else '<a:noFill/>'
    av=f'<a:gd name="adj" fmla="val {adj}"/>' if adj is not None else ''
    ins=emu(inset)
    fit='<a:normAutofit/>' if autofit else '<a:noAutofit/>'
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
      f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="{geom}"><a:avLst>{av}</a:avLst></a:prstGeom>{fillx}<a:ln><a:noFill/></a:ln></p:spPr>'
      f'<p:txBody><a:bodyPr wrap="square" lIns="{ins}" tIns="{ins}" rIns="{ins}" bIns="{ins}" rtlCol="0" anchor="{anchor}">{fit}</a:bodyPr><a:lstStyle/>{"".join(paras)}</p:txBody></p:sp>')
def shape(name,x,y,w,h,geom,fill,paras=None,anchor='ctr',shadow=False):
    i=nid()
    sh='<a:effectLst><a:outerShdw blurRad="152400" dist="38100" dir="5400000" algn="t" rotWithShape="0"><a:srgbClr val="000000"><a:alpha val="25000"/></a:srgbClr></a:outerShdw></a:effectLst>' if shadow else ''
    body=f'<p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" rtlCol="0" anchor="{anchor}"><a:noAutofit/></a:bodyPr><a:lstStyle/>{"".join(paras)}</p:txBody>' if paras else ''
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
      f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{fill}"/></a:solidFill><a:ln><a:noFill/></a:ln>{sh}</p:spPr>{body}</p:sp>')
def picture(name,rid,x,y,w,h,descr,round_adj=None,shadow=True):
    i=nid()
    geom=f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val {round_adj}"/></a:avLst></a:prstGeom>' if round_adj is not None else '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
    sh='<a:effectLst><a:outerShdw blurRad="254000" dist="76200" dir="5400000" algn="t" rotWithShape="0"><a:srgbClr val="000000"><a:alpha val="20000"/></a:srgbClr></a:outerShdw></a:effectLst>' if shadow else ''
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{i}" name="{name}" descr="{escape(descr)}"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
      f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
      f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>{geom}{sh}</p:spPr></p:pic>')
def header_title(runs):
    # same position/style as the original deck's title in the copper header bar
    i=nid()
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Title"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
      f'<p:spPr><a:xfrm><a:off x="1495425" y="118510"/><a:ext cx="9201150" cy="523220"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
      f'<p:txBody><a:bodyPr wrap="square" rtlCol="0" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/>{para(runs,"ctr")}</p:txBody></p:sp>')
def slide_xml(shapes):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
     '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
     '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
     + ''.join(shapes) + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')
def rels(images):
    r=['<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout2.xml"/>']
    for rid,f in images: r.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/{f}"/>')
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(r)+'</Relationships>'

# --- structure: 11 slides from slide1
for n in range(10):
    subprocess.run(['python3',SK+'add_slide.py',B,'slide1.xml'],check=True,capture_output=True)
slides=sorted([f for f in os.listdir(B+'ppt/slides') if f.endswith('.xml')],key=lambda f:int(re.findall(r'\d+',f)[0]))
assert len(slides)==11, slides
pres=open(B+'ppt/presentation.xml').read()
relsP=open(B+'ppt/_rels/presentation.xml.rels').read()
# order slides by sldIdLst as written
ids=re.findall(r'<p:sldId [^>]*r:id="(rId\d+)"',pres)
rmap=dict(re.findall(r'Id="(rId\d+)"[^>]*Target="slides/(slide\d+\.xml)"',relsP))
rmap.update({k:v for v,k in re.findall(r'Target="slides/(slide\d+\.xml)"[^>]*Id="(rId\d+)"',relsP)})
order=[rmap[i] for i in ids]
print('order',order)
for f in ['image2.png','image3.jpeg','image4.jpeg','image5.jpeg']:
    pass
os.makedirs(B+'ppt/media',exist_ok=True)

# --- cover
shutil.copy(S+'stage/cover_strip.png',B+'ppt/media/cover_strip.png')
cov=[]
cov.append(textbox('Cover Title',0.9,1.3,11.53,1.95,[para([run('EPTC 2026 Closing Ceremony',40,DARK,b=True)],'ctr',lnPct=95000),para([run('Lucky Draw',60,COPPER,b=True)],'ctr',lnPct=95000)],anchor='ctr'))
cov.append(textbox('Cover Subtitle',0.9,3.3,11.53,0.45,[para([run('10 prizes  ·  Prize reveal &amp; winner announcement',18,GREY)],'ctr')]))
cov.append(picture('Prize Line-up','rId2',1.0,4.0,11.33,11.33*0.17,'Line-up of lucky draw prizes',shadow=False))
open(B+'ppt/slides/'+order[0],'w').write(slide_xml(cov))
open(B+'ppt/slides/_rels/'+order[0]+'.rels','w').write(rels([('rId2','cover_strip.png')]))

# --- prize slides
for (key,num,suf,title,name,detail),sf in zip(PRIZES,order[1:]):
    _id[0]=100
    med=f'prize_{key}.jpg'; shutil.copy(S+f'stage/{key}.jpg',B+'ppt/media/'+med)
    sh=[]
    if suf: truns=[run(num,28,'FFFFFF'),run(suf,28,'FFFFFF',base='30000'),run(' Prize',28,'FFFFFF')]
    else: truns=[run('Grand Prize',28,'FFFFFF')]
    sh.append(header_title(truns))
    # photo stage
    pw=6.75; ph=pw*1400/1800
    sh.append(picture('Prize Photo','rId2',0.6,1.07,pw,ph,f'{title}: {name}'.replace('&amp;','&'),round_adj=3500))
    X=7.85; RW=4.9
    # rank badge
    if suf: bp=[para([run(num,40,'FFFFFF',b=True),run(suf,22,'FFFFFF',b=True,base='45000')],'ctr')]
    else:   bp=[para([run('GRAND',19,'FFFFFF',b=True)],'ctr')]
    sh.append(shape('Rank Badge',X,1.2,1.3,1.3,'ellipse',COPPER,bp,shadow=True))
    sh.append(textbox('Prize Label',X+1.55,1.42,RW-1.55,0.9,[para([run('EPTC 2026',13,GREY,b=True,spc=300)],'l'),para([run('LUCKY DRAW',13,COPPER,b=True,spc=300)],'l')],anchor='ctr'))
    sh.append(textbox('Prize Item',X,2.7,RW,2.15,[para([run(name,28,DARK,b=True)],'l',spcAft=8,lnPct=92000),para([run(detail,16,GREY)],'l')],anchor='ctr'))
    sh.append(shape('Winner Box',X,5.05,RW,1.35,'roundRect',TINT))
    sh.append(textbox('Winner Label',X+0.3,5.17,RW-0.6,0.35,[para([run('WINNER',13,COPPER,b=True,spc=400)],'l')]))
    sh.append(textbox('Winner Name',X+0.3,5.5,RW-0.6,0.8,[para([run('',24,DARK,b=True)],'l')],anchor='ctr',autofit=True))
    open(B+'ppt/slides/'+sf,'w').write(slide_xml(sh))
    open(B+'ppt/slides/_rels/'+sf+'.rels','w').write(rels([('rId2',med)]))

# content types for jpg
ct=open(B+'[Content_Types].xml').read()
if 'Extension="jpg"' not in ct:
    ct=ct.replace('<Default Extension="xml"','<Default Extension="jpg" ContentType="image/jpeg"/><Default Extension="xml"')
open(B+'[Content_Types].xml','w').write(ct)
# title metadata
core=open(B+'docProps/core.xml').read()
core=re.sub(r'<dc:title>.*?</dc:title>','<dc:title>EPTC 2026 Closing Ceremony Lucky Draw</dc:title>',core)
open(B+'docProps/core.xml','w').write(core)
subprocess.run(['python3',SK+'clean.py',B],check=True)
out=S+'EPTC_2026_Closing_Ceremony_Lucky_Draw.pptx'
if os.path.exists(out): os.remove(out)
subprocess.run(f'cd "{B}" && zip -qXrD "{out}" .',shell=True,check=True)
print('wrote',out)
