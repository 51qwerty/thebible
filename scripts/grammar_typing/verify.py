import sys,os,re,subprocess,difflib,glob,unicodedata
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
book=sys.argv[1]
def ocr(n):
    out=f'/tmp/gr/{book}/ocr/{n}.txt'
    if not os.path.exists(out):
        a=Image.open(f'/tmp/gr/{book}/halves/{n}_1.jpg');b=Image.open(f'/tmp/gr/{book}/halves/{n}_2.jpg')
        im=Image.new('RGB',(max(a.width,b.width),a.height+b.height),'white');im.paste(a,(0,0));im.paste(b,(0,a.height))
        p=f'/tmp/gr/{book}/ocr/{n}.png';im.save(p)
        t=subprocess.run(['tesseract',p,'-','-l','eng+grc'],capture_output=True,text=True,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout
        open(out,'w').write(t);os.remove(p)
def words(s):
    s=re.sub(r'-\n','',s.replace('¶ ','').replace('æ','ae').replace('œ','oe'))
    return [w.lower() for w in re.findall(r'[A-Za-z]{2,}|\d+',s)]
os.makedirs(f'/tmp/gr/{book}/ocr',exist_ok=True)
names=sorted(os.path.basename(f)[:-6] for f in glob.glob(f'/tmp/gr/{book}/halves/*_1.jpg'))
with ThreadPoolExecutor(os.cpu_count()) as ex: list(ex.map(ocr,names))
flag={}
for n in names:
    f=f'/tmp/gr/{book}/final/{n}.txt'
    t=words(open(f).read()) if os.path.exists(f) else []
    o=words(open(f'/tmp/gr/{book}/ocr/{n}.txt').read())
    # order-free: tolerant of column order; count OCR words with no typed partner and the reverse
    from collections import Counter
    miss=Counter(o)-Counter(t); extra=Counter(t)-Counter(o)
    sm=difflib.SequenceMatcher(None,o,t,autojunk=False)
    runs=[]
    for op,i1,i2,j1,j2 in sm.get_opcodes():
        a=o[i1:i2];b=t[j1:j2]
        la=sum(1 for w in a if miss[w]); lb=sum(1 for w in b if extra[w])
        if max(la,lb)>=4 and (abs(len(a)-len(b))>=4): runs.append(f'image[{" ".join(a[:10])}] typed[{" ".join(b[:10])}] {len(a)}/{len(b)}')
    if runs: flag[n]=runs
for n,r in flag.items(): print(n,' || '.join(r[:3]))
print(len(flag),'of',len(names),'pages flagged')
