import os,shutil,sys,glob
book=sys.argv[1]; size=12
names=sorted({os.path.basename(f)[:-6] for f in glob.glob(f'/tmp/gr/{book}/halves/*_1.jpg')})
for i in range(0,len(names),size):
    d=f'/tmp/gr/{book}/b{i//size+1:02d}'
    for s in ('pages','haiku','checked'): os.makedirs(f'{d}/{s}',exist_ok=True)
    for n in names[i:i+size]:
        for h in (1,2): shutil.copy(f'/tmp/gr/{book}/halves/{n}_{h}.jpg',f'{d}/pages/')
    open(f'{d}/pages.txt','w').write('\n'.join(names[i:i+size])+'\n')
print(len(names),(len(names)+size-1)//size)
