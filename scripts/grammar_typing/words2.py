import sys,os,re,difflib,glob
from collections import Counter
sys.argv=[sys.argv[0]]+sys.argv[1:]
book=sys.argv[1]
def words(s):
    s=re.sub(r'-\n','',s.replace('¶ ',''))
    return re.findall(r'[A-Za-zæœÆŒ]{2,}|\d+',s)
vocab=Counter()
names=sorted(os.path.basename(f)[:-4] for f in glob.glob(f'/tmp/gr/{book}/final/*.txt'))
T={n:words(open(f'/tmp/gr/{book}/final/{n}.txt').read()) for n in names}
O={n:words(open(f'/tmp/gr/{book}/ocr/{n}.txt').read()) for n in names}
for n in names: vocab.update(w.lower() for w in T[n]); vocab.update(w.lower() for w in O[n])
out=[]
for n in names:
    sm=difflib.SequenceMatcher(None,O[n],T[n],autojunk=False)
    for op,i1,i2,j1,j2 in sm.get_opcodes():
        if op=='replace' and i2-i1==j2-j1:
            for a,b in zip(O[n][i1:i2],T[n][j1:j2]):
                # the typed word is rare in the book and the machine's word is common
                if a.lower()!=b.lower() and (vocab[b.lower()]<=2 and (vocab[a.lower()]>=3 or a.isdigit()) or b.isdigit() and a.isdigit()): out.append(f'{n}:{b}~{a}')

def noise(x):
    b,a=x.split(':',1)[1].split('~')
    return b.isdigit() and a.isdigit() and (a in (b+'3',b+'1') or a==b.replace('8','3') or a==b.replace('8','3')+'3')
out=[x for x in out if not noise(x)]
print(len(out)); print(' '.join(out))
