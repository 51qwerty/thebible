import sys,os,re,difflib,subprocess,csv,io
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
book=sys.argv[1]
exec(open("/tmp/gr/work/words2.py").read().replace("print(len(out)); print(' '.join(out))",""))
want={}
for x in out:
    n,rest=x.split(':',1); b,a=rest.split('~'); want.setdefault(n,[]).append((b,a))
def run(n):
    a=Image.open(f'{book}/halves/{n}_1.jpg');b=Image.open(f'{book}/halves/{n}_2.jpg')
    im=Image.new('RGB',(max(a.width,b.width),a.height+b.height),'white');im.paste(a,(0,0));im.paste(b,(0,a.height))
    p=f'work/x_{n}.png';im.save(p)
    tsv=subprocess.run(['tesseract',p,'-','-l','eng+grc','tsv'],capture_output=True,text=True,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout
    os.remove(p)
    rows=[r for r in csv.DictReader(io.StringIO(tsv),delimiter='\t',quoting=csv.QUOTE_NONE) if r['level']=='5' and r['text'].strip()]
    toks=[(w,r) for r in rows for w in re.findall(r'[A-Za-zæœÆŒ]{2,}|\d+',r['text'])]
    sm=difflib.SequenceMatcher(None,[t for t,_ in toks],T[n],autojunk=False)
    res=[]
    for op,i1,i2,j1,j2 in sm.get_opcodes():
        if op=='replace' and i2-i1==j2-j1:
            for k in range(i2-i1):
                if (T[n][j1+k],toks[i1+k][0]) in want[n]:
                    r=toks[i1+k][1];x,y,w,h=(int(r[q]) for q in ('left','top','width','height'))
                    res.append((n,T[n][j1+k],im.crop((max(0,x-130),max(0,y-8),x+w+130,y+h+8))))
    return res
with ThreadPoolExecutor(4) as ex: res=[r for l in ex.map(run,want) for r in l]
cols=3; cw=520; ch=80
for s in range(0,len(res),60):
    part=res[s:s+60]
    sheet=Image.new('RGB',(cols*cw,((len(part)+cols-1)//cols)*ch),'white'); d=ImageDraw.Draw(sheet)
    for k,(n,t,c) in enumerate(part):
        x,y=(k%cols)*cw,(k//cols)*ch
        c.thumbnail((cw-10,56)); sheet.paste(c,(x+4,y+20)); d.text((x+4,y+4),f'{s+k} {n} typed: {t}',fill='red'); d.line((x,y,x+cw,y),fill='gray')
    sheet.save(f'work/sheet_{book}_{s//60}.png')
print(len(res))
