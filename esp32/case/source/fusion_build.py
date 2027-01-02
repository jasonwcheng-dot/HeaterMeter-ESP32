"""Builds the parts in Fusion 360 from spec.py, as native sketches and extrusions driven by user parameters.
Needs SPEC (path of spec.py), and is run inside Fusion (Scripts and Add-Ins, or Claude's Fusion connection)."""
import adsk.core, adsk.fusion, re, importlib.util, math
VI=adsk.core.ValueInput; P3=adsk.core.Point3D
AP=adsk.core.Application.get()
def load_spec(path):
    s=importlib.util.spec_from_file_location('hmspec',path); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
class Builder:
    def __init__(self,spec,design,comp):
        self.s=spec; self.d=design; self.c=comp; self.V=spec.values(); self.n=0; self.body=None
    def ev(self,e): return float(eval(str(e),{},self.V))
    def params(self,used):
        todo=set(used); 
        while True:                                   # with the parameters that they are made from
            m={k for u in todo for k in re.findall(r'[a-z_][a-z_0-9]*',str(self.s.P[u][0])) if k in self.s.P}-todo
            if not m: break
            todo|=m
        for k,(e,t) in self.s.P.items():
            if k in todo and not self.d.userParameters.itemByName(self.pn(k)): self.d.userParameters.add(self.pn(k),VI.createByString(self.fx(e)),'mm',t)
    def pn(self,k): return 'hm_'+k                    # avoids clashes with Fusion's own names
    def fx(self,e):
        """Expression for Fusion: parameter names prefixed, plain lengths in mm. A factor keeps no unit."""
        s=str(e)
        try: return f'{self.ev(s):.5f} mm' if not re.search('[a-z]',s) else self._fx(s)
        except Exception: return self._fx(s)
    def _fx(self,s):
        out='';pos=0
        for m in re.finditer(r'[a-z_][a-z_0-9]*|\d+\.?\d*',s):
            out+=s[pos:m.start()]; t=m.group(); pos=m.end()
            if t[0].isalpha() or t[0]=='_': out+=self.pn(t)
            else:
                b=s[:m.start()].rstrip(); a=s[m.end():].lstrip()
                out+= t if (b[-1:] in('*','/') or a[:1]=='*') else t+' mm'
        return out+s[pos:]
    def sketch(self,ax,pts=None,circ=None):
        pl={'z':self.c.xYConstructionPlane,'x':self.c.yZConstructionPlane,'y':self.c.xZConstructionPlane}[ax]
        k=self.c.sketches.add(pl); k.isComputeDeferred=False
        full={'z':lambda u,v,w=0:(u,v,w),'x':lambda u,v,w=0:(w,u,v),'y':lambda u,v,w=0:(u,w,v)}[ax]
        o=k.modelToSketchSpace(P3.create(0,0,0)); sp=lambda u,v:k.modelToSketchSpace(P3.create(*[q/10 for q in full(u,v)]))
        q=k.modelToSketchSpace(P3.create(*[t for t in full(1,0)])); uIsX=abs(q.x-o.x)>.5
        q=k.modelToSketchSpace(P3.create(*[t for t in full(0,0,1)])); sgn=1 if q.z-o.z>0 else -1
        D=k.sketchDimensions; G=k.geometricConstraints; O=k.originPoint; H=adsk.fusion.DimensionOrientations
        seen={}
        def fix(pt,u,v):
            for val,ex,isx in((self.ev(u),u,uIsX),(self.ev(v),v,not uIsX)):
                if abs(val)<1e-9:
                    (G.addVerticalPoints if isx else G.addHorizontalPoints)(pt,O); continue
                same=seen.get((isx,str(ex)))
                if same: (G.addVerticalPoints if isx else G.addHorizontalPoints)(pt,same); continue
                seen[(isx,str(ex))]=pt
                g=pt.geometry; d=D.addDistanceDimension(O,pt,H.HorizontalDimensionOrientation if isx else H.VerticalDimensionOrientation,P3.create(g.x/2+.3,g.y/2+.3,0))
                d.parameter.expression=self.fx(ex) if val>0 else '-('+self.fx(ex)+')'
        if circ:
            u,v,d=circ; r=k.sketchCurves.sketchCircles.addByCenterRadius(sp(self.ev(u),self.ev(v)),self.ev(d)/20); fix(r.centerSketchPoint,u,v)
            g=r.centerSketchPoint.geometry; D.addDiameterDimension(r,P3.create(g.x+.5,g.y+.5,0)).parameter.expression=self.fx(d)
        else:
            L=k.sketchCurves.sketchLines; ps=[sp(self.ev(u),self.ev(v)) for u,v in pts]; ls=[L.addByTwoPoints(ps[0],ps[1])]
            for p in ps[2:]: ls.append(L.addByTwoPoints(ls[-1].endSketchPoint,p))
            L.addByTwoPoints(ls[-1].endSketchPoint,ls[0].startSketchPoint)
            for pt,(u,v) in zip([ls[0].startSketchPoint]+[l.endSketchPoint for l in ls],pts): fix(pt,u,v)
        if not k.isFullyConstrained: self.loose=getattr(self,'loose',0)+1
        assert k.profiles.count==1,(ax,pts,circ,k.profiles.count)
        return k,sgn
    def extrude(self,k,sgn,a,b,op,taper=None,prof=None):
        E=self.c.features.extrudeFeatures; F=adsk.fusion.FeatureOperations
        i=E.createInput(prof or k.profiles.item(0),{'add':F.JoinFeatureOperation,'cut':F.CutFeatureOperation,'new':F.NewBodyFeatureOperation}[op])
        i.startExtent=adsk.fusion.OffsetStartDefinition.create(VI.createByString(self.fx(a) if sgn>0 else '-('+self.fx(a)+')'))
        L=adsk.fusion.DistanceExtentDefinition.create(VI.createByString('('+self.fx(b)+')-('+self.fx(a)+')'))
        X=adsk.fusion.ExtentDirections; w=X.PositiveExtentDirection if sgn>0 else X.NegativeExtentDirection
        i.setOneSideExtent(L,w,VI.createByString(taper)) if taper else i.setOneSideExtent(L,w)
        if op!='new': i.participantBodies=[self.body]
        r=E.add(i); k.isVisible=False; self.n+=1; return r
    def prim(self,op,o):
        k=o[0]; first=self.body is None; op='new' if first else op
        if k=='box': a,b,c,d,z,y=o[1:]; f=self.extrude(*self.sketch('z',[(a,c),(b,c),(b,d),(a,d)]),z,y,op)
        elif k=='poly': f=self.extrude(*self.sketch(o[1],o[2]),o[3],o[4],op)
        elif k=='cyl':
            ax,u,v,a,b,d,d2=o[1:]; t=None
            if d2: assert abs(abs(self.ev(d2)-self.ev(d))/2-abs(self.ev(b)-self.ev(a)))<1e-6; t='45 deg' if self.ev(d2)>self.ev(d) else '-45 deg'
            f=self.extrude(*self.sketch(ax,circ=(u,v,d)),a,b,op,t)
        elif k=='rbox':
            a,b,c,d,z,y,r,ch=o[1:]; f=self.extrude(*self.sketch('z',[(a,c),(b,c),(b,d),(a,d)]),z,y,'new'); nb=f.bodies.item(0)
            U=adsk.core.ObjectCollection.create(); par=lambda e:abs(e.startVertex.geometry.z-e.endVertex.geometry.z)>1e-4
            [U.add(e) for e in nb.edges if par(e)]; assert U.count==4
            i=self.c.features.filletFeatures.createInput(); i.edgeSetInputs.addConstantRadiusEdgeSet(U,VI.createByString(self.fx(r)),False); self.c.features.filletFeatures.add(i)
            if ch:
                zz=self.ev(y if ch[0]=='z1' else z)/10; fc=[q for q in nb.faces if q.geometry.surfaceType==adsk.core.SurfaceTypes.PlaneSurfaceType and abs(q.pointOnFace.z-zz)<1e-5 and abs(q.geometry.normal.z)>.9][0]
                U=adsk.core.ObjectCollection.create(); [U.add(e) for e in fc.edges]; i=self.c.features.chamferFeatures.createInput2(); i.chamferEdgeSets.addEqualDistanceChamferEdgeSet(U,VI.createByString(self.fx(ch[1])),False); self.c.features.chamferFeatures.add(i)
            if not first:
                t=adsk.core.ObjectCollection.create(); t.add(nb); i=self.c.features.combineFeatures.createInput(self.body,t); i.operation={'add':adsk.fusion.FeatureOperations.JoinFeatureOperation,'cut':adsk.fusion.FeatureOperations.CutFeatureOperation}[op]; self.c.features.combineFeatures.add(i)
        elif k=='text':
            s,x,y,h,a,b=o[1:]; x,y,h=map(self.ev,(x,y,h)); q=self.c.sketches.add(self.c.xYConstructionPlane); w=len(s)*h
            i=q.sketchTexts.createInput2(s,h/10); A=adsk.core
            i.setAsMultiLine(P3.create((x-w)/10,(y-h)/10,0),P3.create((x+w)/10,(y+h)/10,0),A.HorizontalAlignments.CenterHorizontalAlignment,A.VerticalAlignments.MiddleVerticalAlignment,0)
            i.fontName='Arial'; i.textStyle=adsk.fusion.TextStyles.TextStyleBold; t=q.sketchTexts.add(i); f=self.extrude(q,1,a,b,op,prof=t); q.isVisible=False
        if first: self.body=(nb if k=='rbox' else f.bodies.item(0))
    def build(self,name,ops):
        used={k for _,o in ops for k in re.findall(r'[a-z_][a-z_0-9]*',' '.join(str(t) for t in flat(o[1:]) )) if k in self.s.P}
        self.params(used)
        for j,(op,o) in enumerate(ops):
            try: self.prim(op,o)
            except Exception as e: raise RuntimeError(f'{name} step {j} {op} {o}: {e}')
        self.body.name=name; return self.body
def flat(o):
    for t in o:
        if isinstance(t,(tuple,list)): yield from flat(t)
        elif t is not None: yield t
