import sys,os
from PIL import Image
S=os.path.join(os.path.dirname(os.path.abspath(__file__)),"snaps"); n=sys.argv[1].split(); im=[Image.open(os.path.join(S,x+".jpg")) for x in n]; h=int(sys.argv[2])
im=[i.resize((i.width*h//i.height,h)) for i in im]; c=int(sys.argv[3]); rows=[im[i:i+c] for i in range(0,len(im),c)]
o=Image.new("RGB",(max(sum(i.width for i in r) for r in rows),h*len(rows)))
for y,r in enumerate(rows):
    x=0
    for i in r: o.paste(i,(x,y*h)); x+=i.width
o.save(os.path.join(S,"sheet.jpg"),quality=90)
