"""Simple 3D shapes for the parts that KiCad's library has no model for. Sizes from the datasheets; * = height estimated."""
import cadquery as cq, sys
O=sys.argv[1]
bx=lambda x0,x1,y0,y1,z0,z1: cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0,centered=False).translate((x0,-y1,z0))   # y as in the footprint, down
def save(n,parts):
    a=cq.Assembly()
    for i,(s,c) in enumerate(parts): a.add(s,color=cq.Color(*c),name=f'p{i}')
    a.save(f'{O}/{n}.step')
K,G,W,Y,P=(.12,.12,.12),(.75,.75,.75),(.9,.9,.88),(.95,.8,.1),(.05,.2,.12)
save('Bourns_SRP1038A',[(bx(-5.5,5.5,-5,5,.1,4),K),(bx(-6,-3.6,-1.5,1.5,0,.2),G),(bx(3.6,6,-1.5,1.5,0,.2),G)])
sock=[(bx(x-1.27,x+1.27,-1.27,54.61,0,8.5),K) for x in(0,22.86)]; hdr=[(bx(x-1.27,x+1.27,-1.27,54.61,8.5,11),K) for x in(0,22.86)]
save('ESP32-S3-DevKitC-1_on_sockets',sock+hdr+[(bx(-1.32,24.18,-1.1,62.8,11,12.6),P),(bx(2.43,20.43,-7.01,18.5,12.6,13.4),P),(bx(3.2,19.7,-1,17.5,13.4,15.8),G),(bx(2.4,10.4,55.8,63.8,12.6,15.8),G),(bx(12.5,20.5,55.8,63.8,12.6,15.8),G)])
save('Omega_PCC-SMP',[(bx(-8.1,8.1,-19.05,1.27,0,6.5),Y),(bx(-6.4,6.4,-19.1,-19,2,4.5),K)])          # *
neck=cq.Workplane('XZ').circle(2).extrude(3.6).translate((0,-5.5,5.5)); save('SameSky_MJ1-2502',[(bx(-3.5,3.5,-6.9,5.5,0,9.5),K),(neck,G)])       # *
save('C_Rect_7.2x4.5',[(bx(-1.1,6.1,-2.25,2.25,.3,9.5),(.7,.1,.1))])
save('Bourns_MF-RHT050',[(bx(-1.2,6.3,-1.55,1.55,1.5,12.7),Y)])
g=cq.Workplane('YZ').circle(2.5).extrude(20).translate((0,0,5)); c=[(bx(x,x+6,-3.1,3.1,0,8),G) for x in(-.5,14.5)]
save('Fuse_5x20_clips',[(g,W)]+c)
save('Texas_WQFN-38_6x4',[(bx(-3,3,-2,2,0,.8),K)])
save('Diodes_PowerDI-5',[(bx(-1.9,2.75,-2,2,.05,1.15),K),(bx(-3.25,-1.9,-1.5,1.5,0,.25),G),(bx(2.6,3.25,-1.4,-.4,0,.25),G),(bx(2.6,3.25,.4,1.4,0,.25),G)])
can=lambda d,p,h: [(cq.Workplane('XY').circle(d/2).extrude(h).translate((p/2,0,0)),(.15,.2,.35))]
save('Panasonic_FR_10x14',can(10,5,14)); save('Panasonic_FR_6.3x12.7',can(6.3,2.5,12.7))      # greatest seated heights; KiCad's own models are lower
save('LCD_16x2_80x36mm',[(bx(-8,72,-2.5,33.5,6,7.6),P),(bx(-3.5,67.5,3,28,7.6,16.5),K),(bx(-.3,64.3,8.2,22.7,16.5,16.6),(.25,.35,.95)),(bx(-1.27,39.4,-1.27,1.27,0,6),K)]+[(bx(x-2,x+2,y-2,y+2,0,6),W) for x in(-5.5,69.5) for y in(0,31)])   # *
save('ESwitch_TL6300',[(bx(.25,12.25,-3.5,8.5,0,3.9),K),(cq.Workplane('XY').circle(3.4).extrude(3.4).translate((6.25,-2.5,3.9)),(.3,.3,.3))])      # body height *; the tip is at 7.3
save('Bourns_3386P',[(bx(-4.83,4.79,-7.36,2.27,0,4.8),(.1,.3,.7))])
