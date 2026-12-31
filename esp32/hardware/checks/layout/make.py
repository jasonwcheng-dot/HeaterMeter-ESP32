"""Manufacturing and assembly numbers from the board file. Run with KiCad's Python: make.py board.kicad_pcb"""
import pcbnew,math,sys
b=pcbnew.LoadBoard(sys.argv[1]); m=pcbnew.ToMM; OX=OY=40; FP={f.GetReference():f for f in b.GetFootprints()}
HAND=lambda r: r[:3]=='FID' or r[0]=='H' or r[:2]=='TP'
def box(i): r=i.GetBoundingBox(); return m(r.GetLeft())-OX,m(r.GetTop())-OY,m(r.GetRight())-OX,m(r.GetBottom())-OY
def body(f):
    B=[box(p) for p in f.Pads()]+[box(g) for g in f.GraphicalItems() if g.GetClass()=='PCB_SHAPE' and g.GetLayer() in(pcbnew.F_Fab,pcbnew.B_Fab)]
    return min(q[0] for q in B),min(q[1] for q in B),max(q[2] for q in B),max(q[3] for q in B)
gap=lambda a,c: math.hypot(max(a[0]-c[2],c[0]-a[2],0),max(a[1]-c[3],c[1]-a[3],0))
smd={r for r,f in FP.items() if all(p.GetAttribute()==pcbnew.PAD_ATTRIB_SMD or p.GetNumber() in('','9','39','40') for p in f.Pads()) and not HAND(r)}
tht={r for r in FP if r not in smd and not HAND(r)}; user={r for r in FP if FP[r].IsFlipped()}
BD={r:body(f) for r,f in FP.items()}
print('factory parts',len(smd),'builder parts',len(tht),'on the user side',sorted(user)); print('factory parts on the user side',sorted(smd&user))
print('\nJoints of user-side parts, soldered from the other side: nearest other part (iron needs about 2mm)')
R=[]
for r in sorted(user):
    for p in FP[r].Pads():
        if not p.GetNumber(): continue
        q=box(p); g,o=min((gap(q,BD[k]),k) for k in BD if k not in user and not HAND(k) and k!='U11'); R.append((round(g,2),r+'.'+p.GetNumber(),o))
print(sorted(R)[:14])
print('\nJoints soldered from the user side: nearest user-side part'); R=[]
for r in sorted(tht-user):
    for p in FP[r].Pads():
        if p.GetNumber(): g,o=min((gap(box(p),BD[k]),k) for k in user); R.append((round(g,2),r,o))
print('under or within 2mm of',sorted({(r,o) for g,r,o in R if g<2}))
print('\nSmallest gaps between part bodies on the component side')
L=[r for r in BD if r not in user and not HAND(r)]; print(sorted((round(gap(BD[a],BD[c]),2),a,c) for i,a in enumerate(L) for c in L[i+1:] if gap(BD[a],BD[c])<.35 and 'U11' not in(a,c)))
print('\nCeramics close to places that bend the board: buttons, mounting holes, jacks, board edge')
bend=[(r,BD[r]) for r in('SW1','SW2','SW3','SW4','H1','H2','H3','H4','J1','J2','J7','J3','J4','J5','J6')]
C=[]
for r in sorted(smd):
    if r[0]!='C': continue
    q=BD[r]
    for n,k in bend:
        if n[:2]=='SW':
            g=min(gap(q,box(p)) for p in FP[n].Pads() if p.GetNumber())
        else: g=gap(q,k)
        if g<3: C.append((round(g,2),r,n))
    e=min(q[0],q[1],119.5-q[2],122.5-q[3])
    if e<4: C.append((round(e,2),r,'edge'))
print(sorted(C))
print('\nMounting holes: nearest part (M3 head needs 3.2mm from the centre)')
for h in('H1','H2','H3','H4'):
    c=FP[h].GetPosition(); x,y=m(c.x)-OX,m(c.y)-OY; g,o=min((gap((x,y,x,y),BD[k]),k) for k in BD if not HAND(k)); print(h,round(g,2),o,end='; ')
print()
# ---- holes, tracks and print
import collections
H=[]
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: p=t.GetPosition(); H.append((m(p.x)-40,m(p.y)-40,m(t.GetDrillValue()),(m(t.GetWidth(pcbnew.F_Cu))-m(t.GetDrillValue()))/2,'via',t.GetNetname(),1))
for f in b.GetFootprints():
    for p in f.Pads():
        d=p.GetDrillSize()
        if d.x: q=p.GetPosition(); s=p.GetSize(); dd=(m(d.x),m(d.y)); H.append((m(q.x)-40,m(q.y)-40,min(dd),min((m(s.x)-dd[0])/2,(m(s.y)-dd[1])/2),f.GetReference()+'.'+p.GetNumber(),p.GetNetname(),p.GetAttribute()!=pcbnew.PAD_ATTRIB_NPTH))
print('holes',len(H),'sizes',sorted(collections.Counter(round(h[2],2) for h in H).items()))
print('least ring',sorted((round(h[3],3),h[4]) for h in H if h[6])[:6]); 
R=[(round(math.hypot(a[0]-c[0],a[1]-c[1])-a[2]/2-c[2]/2,3),a[4],c[4],round(a[0],1),round(a[1],1)) for i,a in enumerate(H) for c in H[i+1:] if abs(a[0]-c[0])<4 and abs(a[1]-c[1])<4]
print('hole to hole',sorted(R)[:6])
print('pads with via inside:',[(f.GetReference(),p.GetNumber()) for f in b.GetFootprints() for p in f.Pads() if p.GetAttribute()==pcbnew.PAD_ATTRIB_SMD for h in H if h[4]=='via' and p.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(h[0]+40),pcbnew.FromMM(h[1]+40)),pcbnew.FromMM(h[2]/2))])
print('widths',sorted(collections.Counter(round(m(t.GetWidth()),2) for t in b.GetTracks() if t.Type()!=pcbnew.PCB_VIA_T).items()))
T=[g for g in list(b.Drawings())+[i for f in b.GetFootprints() for i in list(f.GraphicalItems())+[f.Reference(),f.Value()]] if g.GetClass() in('PCB_TEXT','PCB_FIELD') and g.GetLayer() in(pcbnew.F_SilkS,pcbnew.B_SilkS) and g.IsVisible()]
print('text heights',collections.Counter((round(m(g.GetTextHeight()),2),round(m(g.GetTextThickness()),2)) for g in T))
print('smd sides',collections.Counter(f.IsFlipped() for f in b.GetFootprints()))
print('fids',[(f.GetReference(),m(f.GetPosition().x)-40,m(f.GetPosition().y)-40) for f in b.GetFootprints() if f.GetReference().startswith('FID')])
