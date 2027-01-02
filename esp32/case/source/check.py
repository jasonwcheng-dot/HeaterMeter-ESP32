"""Fit checks. python check.py BOARD.step FOLDER_WITH_PART_STEPS"""
import cadquery as cq, sys, math
from multiprocessing import get_context
STEP,D=sys.argv[1:3]
V3=cq.Vector; bb=lambda s:s.BoundingBox()
load=lambda n:cq.importers.importStep(f'{D}/{n}.step').val()
cyl=lambda x,y,z0,z1,d:cq.Solid.makeCylinder(d/2,z1-z0,V3(x,y,z0))
hexn=lambda x,y,z0,h=2.4:cq.Workplane('XY').polygon(6,5.5/math.cos(math.pi/6)).extrude(h).translate((x,y,z0)).val()
comp=cq.Compound.makeCompound
b=cq.importers.importStep(STEP).val().rotate(V3(0,0,0),V3(1,0,0),180).translate(V3(0,122.5,0))
S=[s for s in b.Solids() if bb(s).zlen>1.0 or bb(s).xlen>20]
B=comp(S); f,c,btn,leg,plate=map(load,('front','back-cover','button-cap','stand-leg','wall-plate'))
mv=lambda s,x=0,y=0,z=0:s.translate(V3(x,y,z))
XY=[(38.3,45),(81.3,45),(59.8,62),(59.8,28)]
btn2,seal=load('button-cap-no-seal'),load('button-seal-tpu'); seals=comp([mv(seal,x,y) for x,y in XY]); caps2=comp([mv(btn2,x,y) for x,y in XY])
caps=lambda d:comp([mv(btn,x,y,d) for x,y in XY])
cov=comp([cyl(x,y,-15.1,.9,3).fuse(cyl(x,y,-18.1,-15.1,5.5)) for x in(8,111.5) for y in(-4.7,127.2)])
covn=comp([hexn(x,y,-3.1) for x in(8,111.5) for y in(-4.7,127.2)])
heads=comp([cyl(x,y,-4.65,-1.65,5.5) for x in(4.3,115.2) for y in(4.3,118.2)])
bscr=lambda z:comp([cyl(x,y,z,z+12,3).fuse(cyl(x,y,z-3,z,5.5)) for x in(22.25,97.25) for y in(16,91)])
bn=comp([hexn(x,y,-19) for x in(22.25,97.25) for y in(16,91)])
pads=c.intersect(comp([cyl(x,y,-19.5,-16,11) for x in(22.25,97.25) for y in(16,91)]))
J=[('board in front',f,B),('board in cover',c,B),('front/cover',f,c),('cover screws/front',f,cov),('cover screws/cover',c,cov),('cover screws/board',cov,B),('cover nuts/front',f,covn),
 ('board screw heads/cover',c,heads),('board screw heads/parts',heads,comp([s for s in S if bb(s).xlen<100])),('back screws/cover',c,bscr(-27)),('back screws/leg',leg,bscr(-27)),('back screws/plate',plate,bscr(-27)),('back nuts/cover',c,bn),
 ('back screws/board',B,bscr(-27)),('light pipe',f,mv(load('light-pipe'),90.7,68)),('window/front',f,load('window')),('window/screen',B,load('window')),('frame/front',f,load('screen-frame')),('frame/screen',B,load('screen-frame')),
 ('leg/cover',c,leg),('leg 2/cover',c,mv(leg,75)),('plate/cover',c,plate),('leg/front',f,leg)]
J+=[(f'board going in, {d} out',f,mv(B,z=-d)) for d in(1,3,6,10,15)]+[(f'cover going on, {d} out',c,mv(B,z=d)) for d in(1,3,6,10,15)]+[(f'cover/front, {d} out',f,mv(c,z=-d)) for d in(.3,1,2)]
J+=[('fit-test-front/board',B,load('fit-test-front'))]
J+=[('seals/board',B,seals),('seals/caps',seals,caps(0)),('seals/pillar and wall',f,seals),('no-seal caps/board',B,caps2),('no-seal caps/front',f,caps2)]
J+=[(f'caps moved {d}',f,caps(d)) for d in(.65,0,-.4)]
dist=[('no-seal cap tips to switches',caps2,B),('seals to switches',seals,B),('caps to seals',caps(0),seals),('cap tips to switches',caps(0),B),('window to screen',load('window'),B),('screen frame to screen',load('screen-frame'),B),('back screw tips to parts',bscr(-27),B),('nut pads to parts',pads,B),('board to cover wall/back',c,B),('board to front',f,B)]
def run(j):
    k,n,p,q=j
    if k=='hit':
        i=p.intersect(q); v=i.Volume(); return f'{"CLASH" if v>.01 else "ok   "} {n}'+(f' {v:.2f}mm3 '+str([[round(t,1) for t in(bb(s).xmin,bb(s).xmax,bb(s).ymin,bb(s).ymax,bb(s).zmin,bb(s).zmax)] for s in i.Solids()][:4]) if v>.01 else '')
    return f'gap   {n}: {p.distance(q):.2f}mm'
if __name__=='__main__':
    A=[('hit',*j) for j in J]+[('gap',*j) for j in dist]
    with get_context("spawn").Pool(4) as p:
        for l in p.imap(run,A,chunksize=1): print(l,flush=True)
