import sys
from PIL import Image
d,out,w,cols=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); I=[]
for n in sys.argv[5:]:
    m=Image.open(f'{d}/{n}.png').convert('RGB'); m=m.resize((w,round(m.height*w/m.width))); I.append(m)
R=[I[i:i+cols] for i in range(0,len(I),cols)]; W=Image.new('RGB',(cols*(w+8),sum(max(m.height for m in r)+8 for r in R)),'#888'); y=0
for r in R:
    for i,m in enumerate(r): W.paste(m,(i*(w+8),y))
    y+=max(m.height for m in r)+8
W.save(out,quality=88)
