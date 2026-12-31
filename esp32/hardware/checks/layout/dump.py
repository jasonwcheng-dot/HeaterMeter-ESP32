"""Write the finished copper of the board to geo.json, for the other checks here. Runs with KiCad's own Python:
   python3 dump.py ../../kicad/heatermeter-daughter.kicad_pcb geo.json"""
import pcbnew,json,sys
b=pcbnew.LoadBoard(sys.argv[1]); short=lambda n:n.split('/')[-1]; m=pcbnew.ToMM; L={pcbnew.F_Cu:0,pcbnew.In1_Cu:1,pcbnew.In2_Cu:2,pcbnew.B_Cu:3}; o=dict(poly=[],vias=[],pads=[],tracks=[])
c=lambda ps:[[(m(p.x)-40,m(p.y)-40) for p in [ln.CPoint(i) for i in range(ln.PointCount())]] for ln in ps]
def add(net,l,ps):
    for i in range(ps.OutlineCount()): o['poly'].append((net,l,c([ps.Outline(i)])[0],c([ps.Hole(i,h) for h in range(ps.HoleCount(i))])))
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for k,l in L.items():
        if z.IsOnLayer(k): add(short(z.GetNetname()),l,z.GetFilledPolysList(k))
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: p=t.GetPosition(); o['vias'].append((short(t.GetNetname()),m(p.x)-40,m(p.y)-40,m(t.GetDrillValue()),m(t.GetWidth(pcbnew.F_Cu)))); 
    else: a,e=t.GetStart(),t.GetEnd(); o['tracks'].append((short(t.GetNetname()),m(a.x)-40,m(a.y)-40,m(e.x)-40,m(e.y)-40,m(t.GetWidth()),L[t.GetLayer()])); s=pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(s,t.GetLayer(),0,5000,pcbnew.ERROR_INSIDE); add(short(t.GetNetname()),L[t.GetLayer()],s)
for f in b.GetFootprints():
    for p in f.Pads():
        q=p.GetPosition(); d=m(p.GetDrillSize().x); o['pads'].append((f.GetReference(),p.GetNumber(),short(p.GetNetname()),m(q.x)-40,m(q.y)-40,d))
        for k,l in L.items():
            if p.IsOnLayer(k) and p.GetNetname(): s=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(s,k,0,5000,pcbnew.ERROR_INSIDE); add(short(p.GetNetname()),l,s)
json.dump(o,open(sys.argv[2],'w')); print(len(o['poly']))
