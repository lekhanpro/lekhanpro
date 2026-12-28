#!/usr/bin/env python3
"""Draws the star atlas from atlas/data.json: assets/*.svg and the marked part of README.md.

  python3 atlas/draw.py

Angle = date, distance from the middle = weekday (Monday nearest), size = magnitude,
6 - 2.5 log10(contributions). Stars, lines, labels, sentences and alt texts come from the data.
Only the six figures are placed by hand (atlas/projects.json). Everything is drawn and checked
first and written last, so a failure leaves the old pictures alone. Standard library only.
"""
import datetime as dt, json, math, os, re, xml.dom.minidom
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE)
load=lambda n: json.load(open(os.path.join(HERE,n)))
DATA,P,FIG,G=load('data.json'),load('projects.json'),load('figures.json'),load('glyphs.json')
day=dt.date.fromisoformat
S={day(d):n for d,n in DATA['stars'].items()}; WORK={r:[day(d) for d in v if day(d) in S] for r,v in DATA['work'].items()}; TO=day(DATA['to'])
INK={'light':dict(ink='#13202b',paper='#ffffff',mark='#c5281c',faint='#93a0a9'),'dark':dict(ink='#dfe7ea',paper='#0a1a29',mark='#ffb627',faint='#5f7688')}
C,R=500,432
X=(0,1000/3,2000/3,1000); Y=(0,384,604,1000)          # three equal columns: every row is one height, so the tiles meet

# ---- geometry
def doy(m,d): return (dt.date(2026,m,28 if (m,d)==(2,29) else d)-dt.date(2026,1,1)).days+1+((m,d)==(2,29))*.5
def ang(d): return ((doy(d.month,d.day)-360)%365)*360/365
def pol(a,r): a=math.radians(a); return C+r*math.sin(a),C-r*math.cos(a)
def ring(w): return R*(.27+.64*w/6)
def pos(d): return pol(ang(d),ring(d.weekday()))
def mag(n): return 6-2.5*math.log10(n)
def size(n): return 3.2+max(0,6-mag(n))**1.5*2.3
def f(v): return f'{v:.1f}'.rstrip('0').rstrip('.').replace('-0','0') if abs(v)<.05 else f'{v:.1f}'.rstrip('0').rstrip('.')
def say(d): return f'{d.day} {d:%B}'
def listing(v): return v[0] if len(v)==1 else ', '.join(v[:-1])+' and '+v[-1]
def many(n,s): return f'{n:,} {s}{"" if n==1 else "s"}'

# ---- lettering, as outlines, so no font has to load
def width(s,sz,face='i',sp=0): return sum(G[face][c][0] for c in s)*sz/G[face]['upem']+sp*(len(s)-1)
def text(x,y,s,sz,face='i'):
    k=sz/G[face]['upem']; cx=0; o=''
    for c in s:
        if G[face][c][1]: o+=f'<path transform="translate({f(cx/k)} 0)" d="{G[face][c][1]}"/>'
        cx+=G[face][c][0]*k
    return f'<g transform="matrix({k:.4f} 0 0 {-k:.4f} {f(x-cx/2)} {f(y)})">{o}</g>'
def rim_text(a,r,s,sz,sp):
    g=G['r']; k=sz/g['upem']; low=90<a%360<270; cx=-width(s,sz,'r',sp)/2; o=''
    for c in s:
        w=g[c][0]*k; t=math.degrees((cx+w/2)/r); b=a-t if low else a+t; x,y=pol(b,r+(sz*.68 if low else 0))
        o+=f'<path transform="translate({f(x)} {f(y)}) rotate({f(b+180*low)}) scale({k:.4f} {-k:.4f}) translate({f(-g[c][0]/2)} 0)" d="{g[c][1]}"/>'; cx+=w+sp
    return o

# ---- what the data says
best=max(S,key=lambda d:(S[d],d)); total=sum(S.values()); top=sorted(S,key=lambda d:(S[d],d),reverse=True)[:3]
count={}
for r in WORK:
    for d in WORK[r]: count[d]=count.get(d,0)+1
hub=max(count,key=lambda d:(count[d],d),default=None)
if hub and count[hub]<3: hub=None
last=max(S)
for p in P:
    m,d=map(int,p['home'].split('-')); h=ang(dt.date(2026,m,d)); off=lambda q:(ang(q)-h+180)%360-180
    p['days']=WORK.get(p['repo'],[]); near=[q for q in p['days'] if abs(off(q))<=46 and (q!=hub or abs(off(hub))<5)]
    near=sorted(sorted(near,key=lambda q:-S[q])[:10],key=off); p['chain']=near
    p['thread']=(near[-1] if near else None) if hub in p['days'] and hub not in near else False   # None: from the figure itself

# ---- a coarse map of what is taken, so that words stay clear of engraving and stars
CELL=4; M=1000//CELL; used=[[0]*M for _ in range(M)]
def mark(x,y,v):
    i,j=int(x//CELL),int(y//CELL)
    if 0<=i<M and 0<=j<M: used[j][i]=max(used[j][i],v)
def outline(p):
    k=p['size']/1200; a=math.radians(p['rot']); o=[]
    for sub in re.findall(r'M[^z]+z',FIG[p['figure']]['sil']):
        v=[int(n) for n in re.findall(r'-?\d+',sub)]; x,y=v[0],v[1]; pts=[(x,y)]
        for i in range(2,len(v)-1,2): x+=v[i]; y+=v[i+1]; pts.append((x,y))
        o.append([(p['x']+((x-600)*math.cos(a)-(y-600)*math.sin(a))*k,p['y']+((x-600)*math.sin(a)+(y-600)*math.cos(a))*k) for x,y in pts])
    return o
for p in P:
    polys=outline(p); q=[t for s in polys for t in s]; p['box']=(min(x for x,_ in q),min(y for _,y in q),max(x for x,_ in q),max(y for _,y in q))
    for j in range(int(p['box'][1]//CELL),int(p['box'][3]//CELL)+1):
        yy=(j+.5)*CELL; cuts=sorted(x1+(yy-y1)*(x2-x1)/(y2-y1) for s in polys for (x1,y1),(x2,y2) in zip(s,s[1:]+s[:1]) if (y1>yy)!=(y2>yy))
        for a,b in zip(cuts[::2],cuts[1::2]):
            for i in range(int(a//CELL),int(b//CELL)+1): mark(i*CELL,yy,6)
for d,n in S.items():
    x,y=pos(d); r=size(n)+2; m=max(1,int(r//3))
    for i in range(-m,m+1):
        for j in range(-m,m+1):
            if i*i+j*j<=m*m: mark(x+i*3,y+j*3,8)
def trail(a,b,v):
    n=int(math.dist(a,b)//CELL)+1
    for i in range(n+1): mark(a[0]+(b[0]-a[0])*i/n,a[1]+(b[1]-a[1])*i/n,v)
for p in P:
    for a,b in zip(p['chain'],p['chain'][1:]): trail(pos(a),pos(b),3)
    if p['thread'] is not False: trail(pos(p['thread']) if p['thread'] else (p['x'],p['y']),pos(hub),1.2)
def cost(x0,y0,x1,y1):
    c=sum(used[j][i] if 0<=i<M and 0<=j<M else 9 for j in range(int(y0//CELL),int(y1//CELL)+1) for i in range(int(x0//CELL),int(x1//CELL)+1))
    out=max(math.dist((x,y),(C,C)) for x in (x0,x1) for y in (y0,y1))-R+6
    return c+max(0,out)*60
def take(x0,y0,x1,y1):
    for i in range(int(x0//CELL),int(x1//CELL)+1):
        for j in range(int(y0//CELL),int(y1//CELL)+1): mark(i*CELL,j*CELL,9)
dates=[]
for d in top:
    x,y=pos(d); s=f'{d.day} {d:%b}, {S[d]:,}'; w,h=width(s,20),15; b=None
    for far in range(6,150,8):
        for a in range(0,360,10):
            r=size(S[d])+far; ux,uy=math.sin(math.radians(a)),-math.cos(math.radians(a)); cx,cy=x+ux*(r+w/2),y+uy*(r+h/2)
            q=cost(cx-w/2-3,cy-h/2-3,cx+w/2+3,cy+h/2+5)+far*.35+(sum(used[int((y+uy*t)//CELL)%M][int((x+ux*t)//CELL)%M] for t in range(int(size(S[d]))+4,int(r),4))*.9 if far>14 else 0)
            if b is None or q<b[0]: b=(q,cx,cy,ux,uy,r,far)
    _,cx,cy,ux,uy,r,far=b; take(cx-w/2-2,cy-h/2-2,cx+w/2+2,cy+h/2+4); dates.append((d,s,cx,cy+h/2,(x+ux*(size(S[d])+3),y+uy*(size(S[d])+3),x+ux*(r-2),y+uy*(r-2)) if far>14 else None))
def name_spot(p,s,sz):
    x0,y0,x1,y1=p['box']; w,h=width(s,sz),sz*.8; mx=(x0+x1)/2; b=None
    for pref,cy0 in ((0,y1+h/2+7),(160,y0-h/2-9),(90,(y0+y1)/2)):
        for dy in range(-40,41,4):
            for dx in range(-150,151,6):
                cx=mx+dx; cy=cy0+dy; q=cost(cx-w/2-3,cy-h/2-2,cx+w/2+3,cy+h/2+3)+pref+abs(dx)*.22+abs(dy)*.45
                if b is None or q<b[0]: b=(q,cx,cy+h*.32)
    return b[1],b[2],w,h
import copy
base=copy.deepcopy(used); names={}
for kind,sz in (('d',27),('p',54)):
    used[:]=copy.deepcopy(base)
    for p in P:
        s=p.get('short',p['name']) if kind=='p' else p['name']; x,y,w,h=name_spot(p,s,sz); names[kind,p['name']]=(x,y,s,sz); take(x-w/2-4,y-h-2,x+w/2+4,y+h*.3)
    if kind=='d': afterwards=copy.deepcopy(used)
used[:]=afterwards
WD=[(w,n) for w,n in enumerate(('Mon','','Wed','','Fri','','Sun')) if n]
wa=min(range(0,360,2),key=lambda a:sum(cost(x-28,y-20,x+28,y+18) for x,y in (pol(a,ring(w)) for w,_ in WD)))

# ---- drawing: a list of pieces, each with the box it covers
def star(x,y,n,t):
    m=mag(n); r=size(n); ink,pap=t['ink'],t['paper']
    def pts(r1,r2,k,o=0): return ' '.join(f'{f(x+q*math.sin(math.pi*i/k+o))},{f(y-q*math.cos(math.pi*i/k+o))}' for i in range(2*k) for q in [r2 if i%2 else r1])
    halo=f'stroke="{pap}" stroke-width="{f(2.4+r*.1)}" paint-order="stroke" stroke-linejoin="round"'
    if m>5.2: return f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r*.8)}" fill="{ink}" {halo}/>'
    if m>=1.5: return f'<polygon points="{pts(r,r*.44,6 if m<3.6 else 5)}" fill="{ink}" {halo}/><circle cx="{f(x)}" cy="{f(y)}" r="{f(r*.17)}" fill="{pap}"/>'
    s=''.join(f'M{f(x)} {f(y)}L{f(x+r*math.sin(a))} {f(y-r*math.cos(a))}L{f(x+r*.27*math.sin(a+math.pi/8))} {f(y-r*.27*math.cos(a+math.pi/8))}z' for a in (i*math.pi/4 for i in range(8)))
    return (f'<polygon points="{pts(r*.7,r*.3,8,math.pi/8)}" fill="{ink}" {halo}/><polygon points="{pts(r,r*.27,8)}" fill="{pap}" stroke="{ink}" stroke-width="1.1" stroke-linejoin="round"/>'
            f'<path fill="{ink}" d="{s}"/><circle cx="{f(x)}" cy="{f(y)}" r="{f(r*.12)}" fill="{pap}" stroke="{ink}"/>')
def sun(i):   # true ecliptic longitude of the sun, i days after 1 January, good to a small fraction of a degree
    n=i+9130.5; g=math.radians(357.528+.9856003*n); return (280.46+.9856474*n+1.915*math.sin(g)+.02*math.sin(2*g))%360
def pieces(theme):
    t=INK[theme]; E=[]; ink,pap,mk,fa=t['ink'],t['paper'],t['mark'],t['faint']
    def add(s,x0=0,y0=0,x1=1000,y1=1000): E.append((x0,y0,x1,y1,s))
    def line(a,b,c,w,ex=''): add(f'<path d="M{f(a[0])} {f(a[1])}L{f(b[0])} {f(b[1])}" stroke="{c}" stroke-width="{w}" fill="none"{ex}/>',min(a[0],b[0])-3,min(a[1],b[1])-3,max(a[0],b[0])+3,max(a[1],b[1])+3)
    def circ(r,w,c=ink,ex=''): add(f'<circle cx="500" cy="500" r="{f(r)}" fill="none" stroke="{c}" stroke-width="{w}"{ex}/>')
    add(f'<circle cx="500" cy="500" r="492" fill="{pap}"/>')
    for r,w in ((R,1.6),(R+9,.7),(R+19,.7),(485,.8),(490,3)): circ(r,w)
    ticks=[]
    for i in range(365):
        d=dt.date(2026,1,1)+dt.timedelta(i); a=ang(d)-.5*360/365; p,q=pol(a,R+19),pol(a,490 if d.day==1 else R+28 if d.day in (11,21) else R+24)
        add(('T',f'M{f(p[0])} {f(p[1])}L{f(q[0])} {f(q[1])}'),min(p[0],q[0])-1,min(p[1],q[1])-1,max(p[0],q[0])+1,max(p[1],q[1])+1)
    edge=[]; prev=None
    for j in range(365*8):
        k=int(sun(j/8)//5)
        if k!=prev: edge.append((k,(j/8+1-360.5)*360/365)); prev=k
    for (k,a),(_,b) in zip(edge,edge[1:]+[(0,edge[0][1]+360)]):
        if k%2==0: p,q=pol(a,R+4.5),pol(b,R+4.5); add(f'<path d="M{f(p[0])} {f(p[1])}A{R+4.5} {R+4.5} 0 0 1 {f(q[0])} {f(q[1])}" fill="none" stroke="{ink}" stroke-width="6"/>',min(p[0],q[0])-6,min(p[1],q[1])-6,max(p[0],q[0])+6,max(p[1],q[1])+6)
    for m in range(1,13):
        first=dt.date(2026,m,1); a=ang(first)+14.8; s=f'{first:%B}'.upper(); x,y=pol(a,470); line(pol(ang(first)-.5,ring(0)),pol(ang(first)-.5,R),fa,.6)
        add(f'<g fill="{ink}"><g class="d">{rim_text(a,464,s,20,6)}</g><g class="p">{rim_text(a,455 if 5<m<9 else 460,s[:3],36,3)}</g></g>',x-100,y-100,x+100,y+100)
    for w in range(7): circ(ring(w),.6,fa,' stroke-dasharray="9 4"' if w==5 else ' stroke-dasharray="1 5"')
    for i in range(365):       # days without a contribution
        d=TO-dt.timedelta(i)
        if d not in S: x,y=pos(d); add(('Q',f'M{f(x)} {f(y)}h0'),x-1,y-1,x+1,y+1)
    for p in P:
        if p['thread'] is not False: line(pos(p['thread']) if p['thread'] else (p['x'],p['y']),pos(hub),ink,1,' stroke-dasharray="2 4"')
    for p in P:
        k=p['size']/1200; h=p['size']*.56; x,y=p['x'],p['y']; add(('F',f'translate({x} {y}) rotate({p["rot"]}) scale({k:.4f}) translate(-600 -600)',p),x-h,y-h,x+h,y+h)
    for i,p in enumerate(P):
        if len(p['chain'])>1:
            q=[pos(d) for d in p['chain']]; d='M'+'L'.join(f'{f(x)} {f(y)}' for x,y in q); b=(min(x for x,_ in q)-4,min(y for _,y in q)-4,max(x for x,_ in q)+4,max(y for _,y in q)+4)
            add(f'<g fill="none"><path d="{d}" stroke="{pap}" stroke-width="4"/><path d="{d}" stroke="{ink}" stroke-width="1.5"/><path class="l" style="animation-delay:{i*4}s" d="{d}" pathLength="1" stroke="{mk}" stroke-width="2.8"/></g>',*b)
    for d in sorted(S,key=lambda d:(S[d],d)):
        x,y=pos(d); r=size(S[d])+6; add(f'{star(x,y,S[d],t)}',x-r,y-r,x+r,y+r)
    def word(x,y,s,sz,c,cls):
        w=width(s,sz)/2+8; add(f'<g class="{cls}" fill="{c}" stroke="{pap}" stroke-width="{int(5.5*G["i"]["upem"]/sz)}" paint-order="stroke" stroke-linejoin="round">{text(x,y,s,sz)}</g>',x-w,y-sz,x+w,y+sz*.4)
    for d,s,x,y,l in dates:
        c=mk if d==best else ink
        if l: line(l[:2],l[2:],pap,5,' class="d"'); line(l[:2],l[2:],c,1.2,' class="d"')
        word(x,y,s,20,c,'d')
    for w,n in WD: x,y=pol(wa,ring(w)); word(x,y+5,n,20,ink,'d')
    for (kind,_),(x,y,s,sz) in names.items(): word(x,y,s,sz,ink,kind)
    a=ang(last); q=[pol(a,R+19),pol(a-1.2,R-10),pol(a+1.2,R-10)]; x,y=q[0]; add(f'<path fill="{mk}" d="M{"L".join(f"{f(u)} {f(v)}" for u,v in q)}z"/>',x-40,y-40,x+40,y+40)
    return E

CSS=('<style>.p{display:none}@media(max-width:180px){.d{display:none}.p{display:inline}}'
 '.l{stroke-dasharray:1 1;stroke-dashoffset:1;opacity:0;animation:l 24s linear infinite}'
 '@keyframes l{0%{stroke-dashoffset:1;opacity:1}8%,15%{stroke-dashoffset:0;opacity:1}18%,to{stroke-dashoffset:0;opacity:0}}'
 '@media(prefers-reduced-motion:reduce){.l{animation:none}}</style>')
SCALE_CSS='<style>.p{display:none}@media(max-width:480px){.d{display:none}.p{display:inline}}</style>'
SUBS={}
def cut(p,which,x0,y0,x1,y1):
    """only the strokes of a figure that touch this tile"""
    key=(p['figure'],which)
    if key not in SUBS:
        SUBS[key]=[]
        for s in re.findall(r'M[^z]+z',FIG[p['figure']][which]):
            v=[int(n) for n in re.findall(r'-?\d+',s)]; x,y=v[0],v[1]; xs,ys=[x],[y]
            for i in range(2,len(v)-1,2): x+=v[i]; y+=v[i+1]; xs.append(x); ys.append(y)
            SUBS[key].append((min(xs),min(ys),max(xs),max(ys),s))
    k=p['size']/1200; a=math.radians(p['rot']); o=''
    for a0,b0,a1,b1,s in SUBS[key]:
        q=[(p['x']+((x-600)*math.cos(a)-(y-600)*math.sin(a))*k,p['y']+((x-600)*math.sin(a)+(y-600)*math.cos(a))*k) for x in (a0,a1) for y in (b0,b1)]
        if min(x for x,_ in q)<x1+1 and max(x for x,_ in q)>x0-1 and min(y for _,y in q)<y1+1 and max(y for _,y in q)>y0-1: o+=s
    return o
def tile(E,theme,c,r):
    x0,x1,y0,y1=X[c],X[c+1],Y[r],Y[r+1]; t=INK[theme]; o=''; run=''; mode=None
    def flush():
        nonlocal o,run,mode
        if run: o+=f'<path d="{run}" stroke="{t["ink"]}" stroke-width=".8"/>' if mode=='T' else f'<path d="{run}" stroke="{t["faint"]}" stroke-width="1.8" stroke-linecap="round"/>'
        run='';mode=None
    for a,b,u,v,s in E:
        if not(a<x1 and u>x0 and b<y1 and v>y0): continue
        if isinstance(s,tuple) and s[0] in 'TQ':
            if mode!=s[0]: flush()
            mode=s[0]; run+=s[1]; continue
        flush()
        if isinstance(s,tuple):
            _,tr,p=s; e=cut(p,'day' if theme=='light' else 'night',x0,y0,x1,y1)
            if e: s=f'<g transform="{tr}"><path fill="{t["paper"]}" d="{cut(p,"sil",x0,y0,x1,y1)}"/><path fill="{t["ink"]}" d="{e}"/></g>'
            else: continue
        o+=s
    flush(); w,h=x1-x0,y1-y0
    # preserveAspectRatio none: the drawing fills the box the browser rounds to, so no hairline is left at a joint
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.4f} {y0} {w:.4f} {h}" width="{w:.4f}" height="{h}" preserveAspectRatio="none">{CSS}{o}</svg>\n'

# ---- words
def about(p):
    d=[q for q in p['days']]; s=f"{p['name']}, drawn as {p['drawn']}."
    if len(d)==1: s+=f" Its star is {say(d[0])}."
    elif d: s+=f" I worked on it on {many(len(d),'day')} in the past year, last on {say(max(d))}."
    return s
by={p['name']:p for p in P}; gh='https://github.com/lekhanpro/'; site='https://www.lekhanhr.online'
busy=[f'{say(d)} with {S[d]:,}' for d in top]
nearby=abs((ang(best)-ang(dt.date(2026,12,26))+180)%360-180)<12
TILES=[[('CycleCare','The November part of the sky, next to the flower of CycleCare.'),('Rewind',about(by['Rewind'])+(f' The brightest star, {say(best)}, stands between its claws.' if nearby else '')),('Notch',about(by['Notch']))],
       [('CycleCare',about(by['CycleCare'])),(None,'The middle of the sky. Opens my website.'),('gitmortem',about(by['gitmortem']))],
       [(None,'The part of the sky for August and September. Opens my website.'),('Kaval',about(by['Kaval'])),('termux-ai-stack',about(by['termux-ai-stack']))]]
def readme():
    o='<p align="center">'
    for r,row in enumerate(TILES):
        for c,(n,alt) in enumerate(row):
            src=f'assets/sky-{r+1}{c+1}'; o+=f'<a href="{gh+by[n]["repo"] if n else site}"><picture><source media="(prefers-color-scheme: dark)" srcset="{src}-dark.svg"><img src="{src}-light.svg" width="33.33%" align="top" alt="{alt}"></picture></a>'
    o+='</p>\n\n'
    o+=f'**{total:,} contributions on {len(S)} days**, up to {say(TO)} {TO.year}.\n\n'
    o+='- **Around the rim** is the date, **out from the middle** is the weekday: Monday closest, Sunday at the edge.\n'
    o+=f'- **The size of a star** is the number of contributions that day. The brightest are {listing(busy)}.\n'
    o+='- **A solid line** joins days on which I worked on that project.'
    if hub: o+=f' **The dotted lines** lead to {say(hub)}, a day I worked on {"all six" if count[hub]==len(P) else f"{count[hub]} of the six"}.'
    ex=sorted({1,6,20,40,100,S[best]} if S[best]>150 else {1,3,8,20,S[best]})
    o+=f'\n\n<picture><source media="(prefers-color-scheme: dark)" srcset="assets/scale-dark.svg"><img src="assets/scale-light.svg" width="100%" alt="Star sizes for {listing([str(n) for n in ex])} contributions in a day."></picture>'
    return o,ex
def main():
    out={}; block,ex=readme()
    for theme in INK:
        E=pieces(theme)
        for r in range(3):
            for c in range(3): out[f'assets/sky-{r+1}{c+1}-{theme}.svg']=tile(E,theme,c,r)
        t=INK[theme]; s=SCALE_CSS
        if theme=='dark': s+=f'<rect width="1000" height="146" rx="73" fill="{t["paper"]}"/>'
        few=[ex[0]]+ex[2:][-3:]
        for cls,row,sz,y in (('d',ex,40,126),('p',few,56,124)):
            s+=f'<g class="{cls}">'
            for i,n in enumerate(row): x=90+i*820/(len(row)-1); s+=star(x,44,n,t)+f'<g fill="{t["ink"]}">{text(x,y,f"{n:,}",sz)}</g>'
            s+='</g>'
        out[f'assets/scale-{theme}.svg']=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 146" width="1000" height="146">{s}</svg>\n'
    for n,s in out.items(): xml.dom.minidom.parseString(s)
    assert sum(map(len,out.values()))<2_000_000,'pictures over 2 MB'
    path=os.path.join(ROOT,'README.md'); md=open(path,encoding='utf8').read(); a,b='<!-- atlas:begin, written by atlas/draw.py -->','<!-- atlas:end -->'
    assert md.count(a)==1 and md.count(b)==1,'the markers in README.md are gone'
    out['README.md']=md[:md.index(a)+len(a)]+'\n'+block+'\n'+md[md.index(b):]
    for n,s in out.items():
        q=os.path.join(ROOT,n)
        if os.path.exists(q) and open(q,encoding='utf8').read()==s: continue
        with open(q+'.new','w',encoding='utf8') as h: h.write(s)
        os.replace(q+'.new',q); print('drew',n)
    print(f'{sum(len(s) for n,s in out.items() if n!="README.md")/1e6:.2f} MB of pictures')
if __name__=='__main__': main()
