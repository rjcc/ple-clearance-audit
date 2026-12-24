"""Draw a supplemental comparison with Pillow. Usage in README."""
import importlib.util
import json
from pathlib import Path
from statistics import mean
import sys
from PIL import Image, ImageDraw, ImageFont

spec = importlib.util.spec_from_file_location("retries", sys.argv[1])
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
tasks = set(json.loads(Path(sys.argv[2]).read_bytes())["tasks"])
data, _ = r.read_tables(Path(sys.argv[3]).read_bytes(), tasks)
ks = [0, 4, 8, 12, 16, 20, 24, 29]
def totals(k):
    runs = [r.evaluate([u for n,u in data.items() if r.family(m) != r.family(n)], row, tasks, k)[0]
            for m,row in data.items()]
    return [mean(col) for col in zip(*runs)]
points = [totals(k) for k in ks]
assert abs(points[2][2]-0.0175364)<1e-6
N="#0C2738"; M="#446575"; T="#00776F"; L="#D8E4E5"; P="#F5F8F7"; R="#B93F26"
im=Image.new("RGB",(1600,900),P)
d=ImageDraw.Draw(im)
fontdir=Path(sys.argv[4]) if len(sys.argv)>4 else Path("C:/Windows/Fonts")
def txt(x,y,s,z=28,color=N,style="s",a="lm"):
    name={"s":"segoeui.ttf","b":"segoeuib.ttf","n":"consola.ttf","g":"georgiab.ttf"}[style]
    font=ImageFont.truetype(str(fontdir/name),z)
    d.text((x,y),str(s),fill=color,font=font,anchor=a)
def line(x,y,X,Y,col=L,w=3): d.line((x,y,X,Y),fill=col,width=w)
txt(68,54,"PLE    /    THE MISSING 120 MM",25,T,"n")
txt(1532,54,"SUPPLEMENT    /    RETRY BUDGET",25,M,"n","rm")
line(68,92,1532,92)
txt(68,148,"Where would a second attempt help most?",51,N,"g")
txt(68,216,"Each line assumes a reviewer always keeps the better answer. No new model runs.",31,M)
X=lambda k: 184+round(k*29.45)
Y=lambda v: 697-round(v*9220)
txt(68,277,"Change in mean reward",25,N,"b")
d.rounded_rectangle((X(8)-23,311,X(8)+23,701),radius=11,fill="#DAEFE9")
for v in range(5):
    y=Y(v/100)
    line(X(0),y,X(29),y,L,2)
    txt(156,y,"+0.0%d"%v if v else "0",26,M,"n","rm")
for k in ks:
    txt(X(k),730,str(k),26,T if k==8 else M,"b" if k==8 else "n","mm")
colors=[R,M,T]
for i,c in enumerate(colors):
    coords=[(X(k),Y(row[i])) for k,row in zip(ks,points)]
    d.line(coords,fill=c,width=6,joint="curve")
    for k,(x,y) in zip(ks,coords):
        w=11 if k==8 else 6
        d.ellipse((x-w,y-w,x+w,y+w),fill=c,outline=P,width=2)
txt((X(0)+X(29))//2,776,"Number of tasks retried, out of 29",27,N,"b","mm")
line(1098,275,1098,764,L,3)
txt(1142,299,"Eight retries",34,N,"b")
for j,(i,label) in enumerate([(2,"Largest variation"),(1,"Random choice"),(0,"Lowest scores")]):
    y=376+j*141
    line(1143,y,1180,y,colors[i],6)
    txt(1200,y,label,28,colors[i],"b")
    txt(1141,y+58,f"+{points[2][i]:.4f}",46,colors[i],"n")
line(68,807,1532,807)
txt(68,848,"Hugging Face   /   terminus-2   /   522 published rewards   /   each model family held out in turn",25,M)
im.save("retry-budget.png",optimize=True)
