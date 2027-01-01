import sys,os,re,subprocess,csv,io,difflib,glob
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
book,listfile,name=sys.argv[1:4]
want={}
for l in open(listfile):
    n,w=l.split(); want.setdefault(n,[]).append(w)
def run(n):
    a=Image.open(f'{book}/halves/{n}_1.jpg');b=Image.open(f'{book}/halves/{n}_2.jpg')
    im=Image.new('RGB',(max(a.width,b.width),a.height+b.height),'white');im.paste(a,(0,0));im.paste(b,(0,a.height))
    p=f'work/f_{n}.png';im.save(p)
    tsv=subprocess.run(['tesseract',p,'-','-l','eng+grc','tsv'],capture_output=True,text=True,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout
    os.remove(p)
    rows=[r for r in csv.DictReader(io.StringIO(tsv),delimiter='\t',quoting=csv.QUOTE_NONE) if r['level']=='5' and r['text'].strip()]
    res=[];used=set()
    for w in want[n]:
        best=max((i for i in range(len(rows)) if i not in used),key=lambda i:difflib.SequenceMatcher(None,rows[i]['text'].lower().strip('.,;:()‘’\''),w.lower()).ratio())
        used.add(best);x,y,wd,h=(int(rows[best][q]) for q in ('left','top','width','height'))
        res.append((n,w,im.crop((max(0,x-110),max(0,y-10),x+wd+110,y+h+10))))
    return res
with ThreadPoolExecutor(4) as ex: res=[r for l in ex.map(run,want) for r in l]
cols=3;cw=520;ch=90
for s in range(0,len(res),60):
    part=res[s:s+60]
    sh=Image.new('RGB',(cols*cw,((len(part)+2)//3)*ch),'white');d=ImageDraw.Draw(sh)
    for k,(n,t,c) in enumerate(part):
        x,y=(k%3)*cw,(k//3)*ch
        c.thumbnail((cw-10,66));sh.paste(c,(x+4,y+20));d.text((x+4,y+4),f'{s+k} {n} typed: {t}',fill='red');d.line((x,y,x+cw,y),fill='gray')
    sh.save(f'work/{name}_{s//60}.png')
print(len(res))
