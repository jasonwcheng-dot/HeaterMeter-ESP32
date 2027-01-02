import cadquery as cq, spec
V=spec.values(); e=lambda s:float(eval(str(s),{},V))
def prim(o):
    k=o[0]
    if k=='box':
        a,b,c,d,f,g=map(e,o[1:7]); assert b>a and d>c and g>f,o
        return cq.Workplane('XY').box(b-a,d-c,g-f,centered=False).translate((a,c,f))
    if k=='rbox':
        a,b,c,d,f,g,r=map(e,o[1:8]); w=cq.Workplane('XY').box(b-a,d-c,g-f,centered=False).translate((a,c,f)).edges('|Z').fillet(r)
        if o[8]: w=w.faces('>Z' if o[8][0]=='z1' else '<Z').edges().chamfer(e(o[8][1]))
        return w
    if k=='cyl':
        ax,u,v,a,b,d,d2=o[1:8]; u,v,a,b,d=map(e,(u,v,a,b,d)); d2=e(d2) if d2 else d; assert b>a,o
        p,n={'z':((u,v,a),(0,0,1)),'x':((a,u,v),(1,0,0)),'y':((u,a,v),(0,1,0))}[ax]
        s=cq.Solid.makeCylinder(d/2,b-a,cq.Vector(*p),cq.Vector(*n)) if d==d2 else cq.Solid.makeCone(d/2,d2/2,b-a,cq.Vector(*p),cq.Vector(*n))
        return cq.Workplane(obj=s)
    if k=='poly':
        ax,pts,a,b=o[1:]; a,b=e(a),e(b); m={'z':lambda u,v:(u,v,a),'x':lambda u,v:(a,u,v),'y':lambda u,v:(u,a,v)}[ax]
        n={'z':(0,0,1),'x':(1,0,0),'y':(0,1,0)}[ax]
        f=cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*m(e(u),e(v))) for u,v in pts],close=True))
        return cq.Workplane(obj=cq.Solid.extrudeLinear(f,cq.Vector(*[q*(b-a) for q in n])))
    if k=='text':
        s,x,y,h,a,b=o[1:]; x,y,h,a,b=e(x),e(y),e(h),e(a),e(b)
        return cq.Workplane('XY').text(s,h*1.38,b-a,kind='bold',font='Liberation Sans').translate((x,y,a))
def build(ops,txt=True):
    w=None
    for op,o in ops:
        if o[0]=='text' and not txt: continue
        q=prim(o); w=q if w is None else (w.union(q) if op=='add' else w.cut(q))
    return w
if __name__=='__main__':
    import sys
    out=sys.argv[1]                               # python cqb.py STEP_FOLDER
    for n,ops in spec.PARTS.items():
        w=build(ops); s=w.val(); b=s.BoundingBox()
        print(f'{n:26s} valid={s.isValid()} solids={w.solids().size()} vol={s.Volume()/1000:.2f}cm3 notext={build(ops,False).val().Volume():.1f} x {b.xmin:.1f}..{b.xmax:.1f} y {b.ymin:.1f}..{b.ymax:.1f} z {b.zmin:.1f}..{b.zmax:.1f}',flush=True)
        cq.exporters.export(w,f'{out}/{n}.step')
