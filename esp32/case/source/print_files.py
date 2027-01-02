"""STEP parts -> STL and 3MF, turned the way they print and sitting on the bed. python print_files.py STEP_FOLDER OUT_FOLDER"""
import cadquery as cq, sys, os, trimesh
V=cq.Vector
TURN={'fit-test-front':((1,0,0),180),'front':((1,0,0),180),'button-cap':((1,0,0),180),'button-cap-no-seal':((1,0,0),180),'stand-leg':((0,1,0),90)}
PRINT=['front','back-cover','button-cap','button-cap-no-seal','button-seal-tpu','light-pipe','screen-frame','stand-leg','wall-plate','fit-test-front','fit-test-jacks-and-nuts']
if __name__=='__main__':
    src,out=sys.argv[1:3]
    for k in('stl','3mf'): os.makedirs(f'{out}/{k}',exist_ok=True)
    for n in PRINT:
        s=cq.importers.importStep(f'{src}/{n}.step').val(); ax,an=TURN.get(n,((1,0,0),0))
        if an: s=s.rotate(V(0,0,0),V(*ax),an)
        b=s.BoundingBox(); s=s.translate(V(-(b.xmin+b.xmax)/2,-(b.ymin+b.ymax)/2,-b.zmin)); w=cq.Workplane(obj=s)
        cq.exporters.export(w,f'{out}/stl/{n}.stl',tolerance=.02,angularTolerance=.15); cq.exporters.export(w,f'{out}/3mf/{n}.3mf',tolerance=.02,angularTolerance=.15)
        m=trimesh.load(f'{out}/stl/{n}.stl'); x=m.extents; bed=m.triangles_center[:,2]<.01
        print(f'{n:25s} watertight={m.is_watertight} {x[0]:.1f}x{x[1]:.1f}x{x[2]:.1f} vol {m.volume/1000:.2f} vs {s.Volume()/1000:.2f} on bed {m.area_faces[bed].sum():.0f}mm2 fits180={max(x[:2])<=180} solids={len(s.Solids())}',flush=True)
