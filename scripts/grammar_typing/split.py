import sys,os
from PIL import Image, ImageOps
book=sys.argv[1]; leaves=[int(x) for x in sys.argv[2:]]
os.makedirs(f'/tmp/gr/{book}/halves',exist_ok=True)
for n in leaves:
    im=Image.open(f'/tmp/gr/{book}/full/{n}.jpg').convert('RGB'); W,H=im.size
    g=ImageOps.grayscale(im).crop((int(W*.03),int(H*.02),int(W*.97),int(H*.98)))
    # threshold relative to the paper, which differs between scans
    hist=g.histogram(); acc=0
    for paper in range(256):
        acc+=hist[paper]
        if acc>g.width*g.height*.6: break
    bx=g.point(lambda v:255 if v<paper*.65 else 0)
    prof=bx.resize((1,bx.height),Image.BOX).load(); cols=bx.resize((bx.width,1),Image.BOX).load()
    ys=[y for y in range(bx.height) if prof[0,y]>0]; xs=[x for x in range(bx.width) if cols[x,0]>0]
    if ys and xs:
        pad=int(W*.025)
        box=(max(0,int(W*.03)+min(xs)-pad),max(0,int(H*.02)+min(ys)-pad),min(W,int(W*.03)+max(xs)+pad),min(H,int(H*.02)+max(ys)+pad))
    else: box=(0,0,W,H)
    c=im.crop(box)
    if c.width>1650: c=c.resize((1650,round(c.height*1650/c.width)),Image.LANCZOS)
    # whiten the paper so that print showing through from the back of a leaf disappears
    c=c.point(lambda v:255 if v>paper*.82 else round(v*255/(paper*.82)))
    w,h=c.size
    p=ImageOps.grayscale(c).point(lambda v:255 if v<170 else 0).resize((1,h),Image.BOX).load()
    mid=min(range(int(h*.42),int(h*.58)),key=lambda y:(sum(p[0,k] for k in range(y-3,y+4)),abs(y-h/2)))
    c.crop((0,0,w,mid)).save(f'/tmp/gr/{book}/halves/p{n:03d}_1.jpg',quality=92)
    c.crop((0,mid,w,h)).save(f'/tmp/gr/{book}/halves/p{n:03d}_2.jpg',quality=92)
