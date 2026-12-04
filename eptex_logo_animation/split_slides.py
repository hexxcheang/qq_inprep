"""Split PPT slide 1 into an EPTC-only slide and an EPTEX-only slide with larger text, then render
all three slides for slides.py.
Usage: python3 split_slides.py <clean.pptx> <work_dir> <assets_dir>
  clean.pptx: the 2-slide deck (slide 1 = EPTC + EPTEX, slide 2 = EPTC + EPTEX summary).
  Writes work_dir/split.pptx + split.pdf and assets_dir/full{1,2,3}_1080.png + bbox.html.
Font sizes are chosen so each new slide's text fills the area between banner and footer."""
import sys, os, re, copy, html as htmllib, subprocess
from lxml import etree
from pptx import Presentation
from pptx.util import Pt, Emu
from PIL import Image

SRC, WORK, AS = sys.argv[1:4]
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
EMU_PX = 6858000 / 1080           # EMU per 1080p pixel
BANNER_H, FOOTER_Y, FOOT_TOP = 114, 984, 948  # px; FOOT_TOP = top of the '*EPTEX is part of…' note

# (body pt, heading pt, space after paragraph pt) per new slide
SIZES = {'eptc': (30, 38, 26), 'eptex': (22, 30, 13)}

def build(tops):
    p = Presentation(SRC)
    s1 = p.slides[0]
    s_new = p.slides.add_slide(s1.slide_layout)
    for ph in list(s_new.shapes): ph._element.getparent().remove(ph._element)
    for el in s1.shapes._spTree.iterchildren():
        if el.tag.endswith('}sp') or el.tag.endswith('}pic') or el.tag.endswith('}grpSp'):
            s_new.shapes._spTree.append(copy.deepcopy(el))
    for rel in s1.part.rels.values():  # pictures etc. (none expected, but keep links valid)
        if 'image' in rel.reltype: s_new.part.rels.get_or_add(rel.reltype, rel.target_part)
    ids = p.slides._sldIdLst; new = ids[-1]; ids.remove(new); ids.insert(1, new)  # order: EPTC, EPTEX, summary
    for key, slide in (('eptc', p.slides[0]), ('eptex', p.slides[1])):
        body, head, gap = SIZES[key]
        tb = [sh for sh in slide.shapes if sh.name == 'TextBox 6'][0]  # the body text box (not the banner title)
        paras = tb.text_frame._txBody.findall(A + 'p')
        keep = paras[:3] if key == 'eptc' else paras[3:]
        for par in paras:
            if par not in keep: par.getparent().remove(par)
        for k, par in enumerate(keep):
            heading = k == 0
            sz = str(int(round((head if heading else body) * 100)))
            for t in par.iter(A + 't'): t.text = t.text.replace('\u2011', '-')  # non-breaking hyphen wraps badly
            for r in par.iter(A + 'rPr', A + 'endParaRPr'): r.set('sz', sz)
            pPr = par.find(A + 'pPr')
            for t in ('spcBef', 'spcAft'):
                e = pPr.find(A + t)
                if e is not None: pPr.remove(e)
            aft = etree.SubElement(pPr, A + 'spcAft'); etree.SubElement(aft, A + 'spcPts').set('val', str(int(gap * 100)))
            pPr.insert(0, aft)  # spacing must precede bullet elements in the schema
            if not heading:  # bullet hanging indent scaled with the font
                ind = int(342900 * body / 18); pPr.set('marL', str(228600 + ind)); pPr.set('indent', str(-ind))
        if key == 'eptc':  # the footnote is about EPTEX; it lives on the EPTEX slide
            for sh in list(slide.shapes):
                if sh.has_text_frame and sh.text_frame.text.startswith('*EPTEX'): sh._element.getparent().remove(sh._element)
        tb.left = Emu(int(40 * EMU_PX)); tb.width = Emu(int((1920 - 80) * EMU_PX))
        tb.top = Emu(int(tops[key] * EMU_PX))
        BODY_WORDS[key] = set(tb.text_frame.text.split())
    os.makedirs(WORK, exist_ok=True)
    p.save(os.path.join(WORK, 'split.pptx'))
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', WORK, os.path.join(WORK, 'split.pptx')],
                   check=True, capture_output=True)
    subprocess.run(['pdftotext', '-bbox-layout', os.path.join(WORK, 'split.pdf'), os.path.join(WORK, 'bbox.html')], check=True)

BODY_WORDS = {}
def extents():
    """Vertical extent (px) of the body text on the two new slides (lines made only of body-text words,
    so the banner, footer and footnote are ignored wherever the body text ends up)."""
    html = open(os.path.join(WORK, 'bbox.html'), encoding='utf-8').read()
    out = []
    for pg, key in zip(re.findall(r'<page.*?</page>', html, re.S), ('eptc', 'eptex')):
        ys = []
        for a, b, body in re.findall(r'<line xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>', pg, re.S):
            words = [htmllib.unescape(w) for w in re.findall(r'>([^<]*)</word>', body) if w.strip()]
            if words and all(w in BODY_WORDS[key] for w in words): ys.append((float(a) * 2, float(b) * 2))
        out.append((min(a for a, _ in ys), max(b for _, b in ys)))
    return out

tops = {'eptc': 130, 'eptex': 130}
build(tops)
ex = extents()
# centre each slide's text in its free area (EPTEX slide keeps clear of the footnote)
for key, k, bottom in (('eptc', 0, FOOTER_Y), ('eptex', 1, FOOT_TOP)):
    h = ex[k][1] - ex[k][0]; free = bottom - BANNER_H
    print(f'{key}: text {h:.0f}px of {free}px free')
    assert h < free - 20, f'{key} text does not fit; reduce SIZES'
    tops[key] += (BANNER_H + (free - h) / 2) - ex[k][0]
build(tops)
print('final extents', extents())
subprocess.run(['pdftoppm', '-r', '288', '-png', os.path.join(WORK, 'split.pdf'), os.path.join(WORK, 'hi')], check=True)
os.makedirs(AS, exist_ok=True)
for k in range(3):
    im = Image.open(os.path.join(WORK, f'hi-{k + 1}.png')).convert('RGB').resize((1920, 1080), Image.LANCZOS)
    im.save(os.path.join(AS, f'full{k + 1}_1080.png'))
os.replace(os.path.join(WORK, 'bbox.html'), os.path.join(AS, 'bbox.html'))
print('done')
