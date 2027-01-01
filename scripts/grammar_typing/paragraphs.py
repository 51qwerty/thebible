"""Adds the paragraph marks the typing left out, from where each line sits on the page (Tesseract line boxes)."""
import sys,os,re,subprocess,csv,io,difflib,glob,statistics
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
book,typed,write=sys.argv[1],sys.argv[2],len(sys.argv)>3
REF=re.compile(r'^(Matt|Mark|Luke|John|Acts|Rom|[12] Cor|Gal|Eph|Phil|Col|[12] Thess|Heb|Jas|[12] Pet|[123] John|Rev|Jude|[12] Tim|Tit)\.? \d+ ?:')
def norm(s): return re.sub(r'\W','',s.replace('¶ ','')).lower()
def boxes(n):
    a=Image.open(f'{book}/halves/{n}_1.jpg');b=Image.open(f'{book}/halves/{n}_2.jpg')
    # each half on its own, so that the left margin is measured inside it
    out=[]
    for h,im in ((1,a),(2,b)):
        p=f'work/p_{n}_{h}.png';im.save(p)
        t=subprocess.run(['tesseract',p,'-','-l','eng+grc','tsv'],capture_output=True,text=True,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout
        os.remove(p)
        lines={}
        for r in csv.DictReader(io.StringIO(t),delimiter='\t',quoting=csv.QUOTE_NONE):
            if r['level']=='5' and r['text'].strip(): lines.setdefault((r['block_num'],r['par_num'],r['line_num']),[]).append(r)
        ls=[]
        for ws in lines.values():
            x=min(int(w['left']) for w in ws);r=max(int(w['left'])+int(w['width']) for w in ws)
            ls.append({'h':h,'x':x,'r':r,'w':im.width,'t':' '.join(w['text'] for w in ws),'y':min(int(w['top']) for w in ws)})
        long=[l for l in ls if l['r']-l['x']>.6*l['w']]
        if long:
            m=sorted(l['x'] for l in long)[len(long)//8]
            for l in ls: l['off']=(l['x']-m)/l['w']; l['cw']=(l['r']-l['x'])/max(len(l['t']),1)/l['w']
            out+=sorted(ls,key=lambda l:l['y'])
    return out
def run(n):
    L=open(f'{typed}/{n}.txt').read().split('\n')
    ocr=boxes(n)
    match={};j=0
    for i,line in enumerate(L):
        k=norm(line)
        if len(k)<8: continue
        best,bj=0,None
        for c in range(j,min(j+8,len(ocr))):
            s=difflib.SequenceMatcher(None,k,norm(ocr[c]['t']),autojunk=False).ratio()
            if s>best: best,bj=s,c
        if best>.5: match[i]=ocr[bj];j=bj+1
    full=[o['cw'] for i,o in match.items() if len(L[i])>45]
    if not full: return n,[]
    big=sorted(full)[int(len(full)*.85)]
    added=[];cut=L.index('---') if '---' in L else len(L)
    for i,line in enumerate(L):
        if i<1 or i>=cut or line.startswith('¶') or i not in match: continue
        o=match[i];prev=L[i-1];po=match.get(i-1)
        if prev.endswith('-') or (i==1): continue
        small=o['cw']<.92*big and len(line)>15
        if small and abs(o['off'])<.018:
            end=re.search(r'[.:][’”)]?$',prev)
            if end and ((po and .025<po['off']<.14 and not prev.startswith('¶')) or REF.match(line)): added.append(i)
        elif not small and .03<o['off']<.09 and re.search(r'[.:;?][’”\')]?$',prev) and po and abs(po['off'])<.02: added.append(i)
    if write and added:
        for i in added: L[i]='¶ '+L[i]
        open(f'{typed}/{n}.txt','w').write('\n'.join(L))
    return n,[L[i][:60] for i in added]
names=sorted(os.path.basename(f)[:-4] for f in glob.glob(f'{typed}/*.txt'))
names=[n for n in names if os.path.exists(f'{book}/halves/{n}_1.jpg')]
with ThreadPoolExecutor(4) as ex: res=list(ex.map(run,names))
print(sum(len(a) for _,a in res))
for n,a in res:
    for x in a: print(n,x)
