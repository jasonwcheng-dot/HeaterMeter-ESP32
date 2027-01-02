"""HeaterMeter ESP32 case: one description, built by Fusion 360 (fusion_build.py) and by CadQuery (check.py).

Millimetres, seen from the user's side with the screen at the top: X right, Y up, Z toward the user.
The board's lower left corner is X0 Y0 and its front face is Z0. Values are expressions of the
parameters below, so they stay editable in Fusion under Modify > Change Parameters.
"""
P = dict([  # name: (value or expression, what it is)
 ('board_w',('119.5','Board width')), ('board_h',('122.5','Board height')), ('pcb_t',('1.6','Board thickness')),
 ('hole_in',('4.3','Board mounting hole, distance from both edges')),
 ('gap',('0.6','Air between the board and the side walls')),
 ('end_room',('7.5','Room above and below the board for the cover screws')),
 ('wall',('2.4','Side wall thickness')), ('front_t',('3.2','Front wall thickness')), ('back_t',('2.8','Back wall thickness')),
 ('front_in',('18','Inside of the front wall, above the board. The screen is about 16.7 up')),
 ('back_room',('18','Clear depth behind the board')),
 ('split_d',('5.5','Joint, behind the back of the board: the middle of the probe jacks')),
 ('lap',('2','How far the front overlaps the back cover')), ('lap_t',('1.2','Thickness of the overlapping skin')),
 ('fit',('0.25','Air between the two halves at the overlap')),
 ('r_in',('3','Inside corner radius')),
 ('m3_tap',('2.8','Hole that an M3 screw cuts its own thread in')), ('m3_clear',('3.4','Hole that an M3 screw passes through')),
 ('m3_head',('6.2','Recess for an M3 socket head')),
 ('nut_press',('5.5','M3 nut recess across the flats, pressed in')), ('nut_slot',('5.7','M3 nut slot width')), ('nut_slot_h',('2.75','M3 nut slot height')),
 ('cov_x',('8','Cover screws, from the left and right edges of the board')), ('cov_y',('4.7','Cover screws, above and below the board')),
 ('scr_x',('59.8','Screen middle, X')), ('scr_y',('99','Screen middle, Y')),
 ('win_w',('74.6','Window recess width, for a 74 x 28 x 2 window')), ('win_h',('28.6','Window recess height')), ('win_t',('2.2','Window recess depth')),
 ('see_w',('66.5','Screen opening width')), ('see_h',('18.4','Screen opening height')),
 ('btn_d',('10','Button cap diameter')), ('btn_air',('0.3','Air around a button cap')), ('btn_up',('1.8','Button caps stand out by')),
 ('tube_z',('8.3','Inner end of the button tubes, above the board')), ('seal_t',('0.6','Button seal thickness, soft TPU')),
 ('sh',('0.25','Layer step that lets a hole print over a recess')),
 ('neck_d',('5.2','Hole for a probe jack neck, 4 wide')),
 ('hood',('6','How far the rain hoods stick out')),
 ('vesa',('75','Spacing of the four screws on the back')), ('back_x',('59.75','Middle of the back screws, X')), ('back_y',('53.5','Middle of the back screws, Y')),
 # worked out from the above
 ('front_out',('front_in+front_t','Front face')), ('back_in',('-(pcb_t+back_room)','Inside of the back wall')), ('back_out',('back_in-back_t','Back face')),
 ('split',('-(pcb_t+split_d)','Joint between the front and the back cover')),
 ('x0',('-gap','Inside of the left wall')), ('x1',('board_w+gap','Inside of the right wall')),
 ('y0',('-end_room','Inside of the bottom wall')), ('y1',('board_h+end_room','Inside of the top wall')),
 ('ox0',('x0-wall','Left face')), ('ox1',('x1+wall','Right face')), ('oy0',('y0-wall','Bottom face')), ('oy1',('y1+wall','Top face')),
 ('r_out',('r_in+wall','Outside corner radius')),
 ('nut_z',('split+4','Face that the cover nuts pull against')), ('cov_seat',('split-8','Face under the heads of the cover screws')),
])
BUTTONS=[('left','38.3','45'),('right','81.3','45'),('up','59.8','62'),('down','59.8','28')]
JACKS=['17','30','43','56']
def box(a,b,c,d,e,f): return ('box',a,b,c,d,e,f)
def rbox(a,b,c,d,e,f,r,ch=None): return ('rbox',a,b,c,d,e,f,r,ch)      # ch: ('z0' or 'z1', size) bevel on that end
def cyl(ax,u,v,a,b,d,d2=None): return ('cyl',ax,u,v,a,b,d,d2)          # d at a, d2 at b: 45 degree cones only
def poly(ax,pts,a,b): return ('poly',ax,pts,a,b)                       # ax z: (x,y)  y: (x,z)  x: (y,z)
def text(s,x,y,h,z0,z1): return ('text',s,x,y,h,z0,z1)
def hexa(x,y,af,a,b,ax='z'):                                          # corners point along X
    h=f'({af})/2'; k=f'({af})*0.57735'; q=f'({af})*0.288675'
    return poly(ax,[(f'{x}+{k}',y),(f'{x}+{q}',f'{y}+{h}'),(f'{x}-{q}',f'{y}+{h}'),(f'{x}-{k}',y),(f'{x}-{q}',f'{y}-{h}'),(f'{x}+{q}',f'{y}-{h}')],a,b)
def stepped(x,y,wide,hole,z,s):
    """Two thin steps above a recess, so that the hole in its ceiling prints without support. s: '+' or '-'."""
    a,b,c=z,f'{z}{s}sh',f'{z}{s}2*sh'; lo=lambda p,q:(p,q) if s=='+' else (q,p)
    return [box(f'{x}-{hole}/2',f'{x}+{hole}/2',f'{y}-{wide}/2',f'{y}+{wide}/2',*lo(a,b)),
            box(f'{x}-{hole}/2',f'{x}+{hole}/2',f'{y}-{hole}/2',f'{y}+{hole}/2',*lo(a,c))]
CORNERS=[(sx,sy) for sx in (0,1) for sy in (0,1)]
cx=lambda s,d:(d if s==0 else f'board_w-{d}')
covers=[(s,t,cx(s,'cov_x'),'-cov_y' if t==0 else 'board_h+cov_y') for s,t in CORNERS]
BACK=[(f'back_x{a}vesa/2',f'back_y{b}vesa/2') for a in '-+' for b in '-+']
# hoods: side, Y of the lower root
HOODS=[('L','56.5'),('L','32.5'),('R','96.5'),('R','62.5')]
def hood(side,y,z0,z1,keep):
    s='-' if side=='L' else '+'; o='ox0' if side=='L' else 'ox1'; i='+' if side=='L' else '-'
    a=[('add',poly('z',[(f'{o}{i}1',y),(f'{o}{s}hood',f'{y}-1.5'),(f'{o}{s}hood',f'{y}+0.3'),(f'{o}{i}1',f'{y}+2.8')],z0,z1))]
    # 45 degree start, so it prints without support
    face,inn=('front_out','-') if keep=='front' else ('back_out','+')
    a.append(('cut',poly('y',[(f'{o}{s}0.01',face),(f'{o}{s}(hood+1)',face),(f'{o}{s}(hood+1)',f'{face}{inn}(hood+1)')],f'{y}-3',f'{y}+4')))
    return a

F=[]; a=lambda *o:F.extend(('add',x) for x in o); c=lambda *o:F.extend(('cut',x) for x in o)
a(rbox('ox0','ox1','oy0','oy1','split-lap','front_out','r_out',('z1','1.2')))
c(rbox('x0','x1','y0','y1','split-lap-1','front_in','r_in'))
c(rbox('ox0+lap_t','ox1-lap_t','oy0+lap_t','oy1-lap_t','split-lap-1','split','r_out-lap_t'))
c(box('ox0-1','x0+1','12','60','split-lap-1','split'), box('x1-1','ox1+1','9','100.5','split-lap-1','split'))      # plain joint at the jacks
for s,t in CORNERS:                                       # board posts and their webs
    X,Y=cx(s,'hole_in'),('hole_in' if t==0 else 'board_h-hole_in')
    a(cyl('z',X,Y,'0','front_in+0.5','7.8'))
    a(box(*(('x0-0.5',X) if s==0 else (X,'x1+0.5')),f'{Y}-1.5',f'{Y}+1.5','1','front_in+0.5'))
    a(box(f'{X}-1.5',f'{X}+1.5',*(('y0-0.5',Y) if t==0 else (Y,'y1+0.5')),'1','front_in+0.5'))
for s,t,X,Y in covers:                                    # columns for the cover nuts
    a(box(*(('x0-0.5','cov_x+5.2') if s==0 else ('board_w-cov_x-5.2','x1+0.5')),*(('y0-0.5','-gap') if t==0 else ('board_h+gap','y1+0.5')),'split','front_in+0.5'))
for s,t in CORNERS:
    X,Y=cx(s,'hole_in'),('hole_in' if t==0 else 'board_h-hole_in')
    c(cyl('z',X,Y,'-1','13','m3_tap'), cyl('z',X,Y,'-1','0.6','m3_clear'))
for s,t,X,Y in covers:
    c(cyl('z',X,Y,'split-1','nut_z+7','m3_clear'), hexa(X,Y,'nut_press','nut_z','nut_z+nut_slot_h'))
    c(box(*((X,f'{X}+6') if s==0 else (f'{X}-6',X)),f'{Y}-nut_slot/2',f'{Y}+nut_slot/2','nut_z','nut_z+nut_slot_h'))
    c(*stepped(X,Y,'nut_press','m3_clear','nut_z','-'))
c(box('scr_x-see_w/2','scr_x+see_w/2','scr_y-see_h/2','scr_y+see_h/2','front_in-1','front_out+1'))
c(box('scr_x-win_w/2','scr_x+win_w/2','scr_y-win_h/2','scr_y+win_h/2','front_in-1','front_in+win_t'))
for n,X,Y in BUTTONS: a(cyl('z',X,Y,'tube_z','front_in+0.5','16.6'))
a(cyl('z','90.7','68','9','front_in+0.5','9'))
for n,X,Y in BUTTONS:
    c(cyl('z',X,Y,'tube_z-1','front_in','13.6'), cyl('z',X,Y,'front_in-1','front_out+1','btn_d+2*btn_air'))
    c(cyl('z',X,Y,'front_in','front_in+1.3','btn_d+2*btn_air+2.6','btn_d+2*btn_air'))
c(cyl('z','90.7','68','8','front_in','5.4'), cyl('z','90.7','68','front_in-1','front_out+1','3.2'))
c(box('ox0-1','x0+1','22-5.1','22+5.1','split-lap-1','-1'), box('ox0-1','-1.8','22-6.8','22+6.8','split-0.1','0.6'))
c(box('ox0-1','x0+1','44.45-8.9','44.45+8.9','split-lap-1','-1'))
c(box('x1-1','ox1+1','84-8.75','84+8.75','split-lap-1','-1'))
for Y in JACKS: c(cyl('x',Y,'split','x1-1','ox1+1','neck_d'), cyl('x',Y,'split','x1+1.4','ox1+1','11'))
for h in HOODS: F.extend(hood(*h,'split' if h[1] in('56.5','32.5','62.5','96.5') else 'split-lap','front_out','front'))
c(box('30','36','oy0-1','y0+0.5','front_in-3','front_in'), box('84','90','oy0-1','y0+0.5','front_in-3','front_in'))
T=lambda s,x,y,h:text(s,x,y,h,'front_out-0.5','front_out')
c(T('HeaterMeter','59.75','7','7.5'),T('DAMPER','14','51','4'),T('NOT','14','45','4'),T('ETHERNET','14','39.2','3.4'),T('USB-C 15V','14','22','3.4'),
  T('PIT','109.5','17','4'),T('FOOD 1','109.5','30','4'),T('FOOD 2','109.5','43','4'),T('FOOD 3','109.5','56','4'),T('TYPE K','109.5','84','4'))
FRONT=F

F=[]
a(rbox('ox0','ox1','oy0','oy1','back_out','split-lap-fit','r_out',('z0','1.2')))
a(rbox('ox0+lap_t+fit','ox1-lap_t-fit','oy0+lap_t+fit','oy1-lap_t-fit','split-lap-1','split-0.15','r_out-lap_t-fit'))
a(box('ox0','x0+0.5','12+fit','60-fit','split-lap-1','split-0.15'), box('x1-0.5','ox1','9+fit','100.5-fit','split-lap-1','split-0.15'))
c(rbox('x0','x1','y0','y1','back_in','split+1','r_in'))
for s,t,X,Y in covers:
    a(box(f'{X}-5.2',f'{X}+5.2',*(('y0-0.5','-gap') if t==0 else ('board_h+gap','y1+0.5')),'back_in-0.5','split'))
for X,Y in BACK: a(cyl('z',X,Y,'back_in-0.5','back_in+3','11'))
a(box('-1.8','x0+0.5','22-4.85','22+4.85','split-1','-5.7'))
for s,t,X,Y in covers:
    c(cyl('z',X,Y,'back_out-1','split+1','m3_clear'), cyl('z',X,Y,'back_out-1','cov_seat','m3_head')); c(*stepped(X,Y,'m3_head','m3_clear','cov_seat','+'))
for X,Y in BACK: c(cyl('z',X,Y,'back_out-1','back_in+4','m3_clear'), hexa(X,Y,'nut_press','back_in+0.6','back_in+4'))
c(box('ox0-1','x0+1','44.45-8.9','44.45+8.9','-17.9','split+1'), box('x1-1','ox1+1','84-8.75','84+8.75','-8.9','split+1'))
for Y in JACKS: c(cyl('x',Y,'split','x1-1','ox1+1','neck_d'), cyl('x',Y,'split','x1+1.4','ox1+1','11'))
for h in HOODS: F.extend(hood(*h,'back_out','split-0.15','back'))
slot=lambda x,y,z:c(box(f'{x}-1.1',f'{x}+1.1',y,z,'back_out-1','back_in+1'))
for X in('4.5','8.5','12.5'): slot(X,'58','80')
for X in('32','36','40','44','48'): slot(X,'100','119')
for X in('72','76','80','84','88'): slot(X,'100','119')
for X in('34','38','42','46','50','54','58','62','66','70','74','78','82','86'): slot(X,'4','20')
c(cyl('z','14.5','114.5','back_out-1','back_in+1','4'))
for X in('30','57','84'): c(box(X,f'{X}+6','oy0-1','y0+0.5','back_in','back_in+3'))
COVER=F

def cap(tip): return [('add',o) for o in (cyl('z','0','0','front_in-2','front_out+btn_up-0.4','btn_d'), cyl('z','0','0','front_out+btn_up-0.4','front_out+btn_up','btn_d','btn_d-0.8'),
  cyl('z','0','0','front_in-2','front_in-0.7','btn_d+3'), cyl('z','0','0','front_in-0.7','front_in+0.8','btn_d+3','btn_d'), cyl('z','0','0',tip,'front_in-1.5','9'))]
BUTTON=cap('tube_z+0.1'); BUTTON2=cap('7.6')           # the second reaches the switch without a seal
# Seal: a TPU lid that stretches over the end of a button tube. The cap presses the switch through it.
F=[]
a(cyl('z','0','0','tube_z-seal_t','tube_z+4.5','18.8')); c(cyl('z','0','0','tube_z','tube_z+5','16.4')); SEAL=F
F=[]; a(cyl('z','0','0','9.2','front_in-0.1','5'), cyl('z','0','0','front_in-1','front_out+0.3','3')); PIPE=F
F=[]
a(box('scr_x-win_w/2+0.2','scr_x+win_w/2-0.2','scr_y-win_h/2+0.2','scr_y+win_h/2-0.2','front_in-0.3','front_in+win_t-0.1'))
c(box('scr_x-see_w/2','scr_x+see_w/2','scr_y-see_h/2','scr_y+see_h/2','front_in-1','front_out'))
FRAME=F
# One leg, used twice. It lies on its side to print. The case leans back 30 degrees.
F=[]
a(poly('x',[('101','back_out'),('101','back_out-8'),('82','back_out-8'),('35.5','-99.3'),('26.7','-94.3'),('-18.3','-16.3'),('oy0-0.3','-16.3'),('oy0-0.3','back_out')],'back_x-vesa/2-6','back_x-vesa/2+6'))
c(poly('x',[('76','back_out-8'),('37.5','-82'),('31.5','-82.5'),('1','back_out-8')],'back_x-vesa/2-7','back_x-vesa/2+7'))
for Y in('back_y-vesa/2','back_y+vesa/2'):
    c(cyl('z','back_x-vesa/2',Y,'back_out-9','back_out+1','m3_clear'), cyl('z','back_x-vesa/2',Y,'-110','back_out-4.6','m3_head'))
def foot(s0,s1,d):                                        # along the sole from the toe, and into it
    p=lambda s,d:(f'{-18.3+.5*s+.866*d:.3f}',f'{-16.3-.866*s+.5*d:.3f}')
    return [p(s0,-1),p(s1,-1),p(s1,d),p(s0,d)]
for q in((5,13.6),(77,85.6)): c(poly('x',foot(*q,1),'back_x-vesa/2-4.3','back_x-vesa/2+4.3'))      # 8mm stick-on rubber feet
LEG=F
# Wall plate: four magnets, or two screws in the keyholes
F=[]
a(rbox('back_x-50','back_x+50','back_y-50','back_y+50','back_out-10','back_out-5','8',None))
for X,Y in BACK: a(cyl('z',X,Y,'back_out-5.5','back_out','11'))
c(box('back_x-26','back_x+26','back_y-28','back_y+24','back_out-11','back_out-4'))
for X,Y in BACK: c(cyl('z',X,Y,'back_out-11','back_out+1','m3_clear'), cyl('z',X,Y,'back_out-11','back_out-4.6','m3_head')); c(*stepped(X,Y,'m3_head','m3_clear','back_out-4.6','+'))
for X in('back_x-38','back_x+38'):
    for Y in('back_y-17.5','back_y+17.5'): c(cyl('z',X,Y,'back_out-9.2','back_out-4','20.4'))
for X in('back_x-18','back_x+18'):
    c(cyl('z',X,'back_y+32.5','back_out-11','back_out-4','9.5'), box(f'{X}-2.3',f'{X}+2.3','back_y+32.5','back_y+41.5','back_out-11','back_out-4'), cyl('z',X,'back_y+41.5','back_out-11','back_out-4','4.6'))
PLATE=F
# Fit test, lying flat: a front template to hold against the board, the jack openings, and a screw and nut block
F=[]                                                       # stands on the front of the board, clear of the switch bodies and solder legs
a(rbox('0','board_w','0','board_h','4.5','6.1','3'))
c(box('scr_x-40.5','scr_x+40.5','scr_y-18.5','scr_y+18.5','-1','7'))
c(box('12','28','12','72','-1','7'), box('96','108','12','72','-1','7'), box('48','72','38','52','-1','7'))
for s,t in CORNERS: a(cyl('z',cx(s,'hole_in'),'hole_in' if t==0 else 'board_h-hole_in','0','4.6','7.8'))
for s,t in CORNERS: c(cyl('z',cx(s,'hole_in'),'hole_in' if t==0 else 'board_h-hole_in','-1','7','m3_clear'))
for n,X,Y in BUTTONS: c(cyl('z',X,Y,'-1','7','btn_d+2*btn_air'))
c(cyl('z','90.7','68','-1','7','4.2'))
TEST1=F
F=[]   # Outside faces up. X is the board's Y. Right wall: Y = Z + 25. Left wall: Y = 33 - Z
a(box('0','96','0','26','0','wall'), box('0','8','25','31','0','wall'), box('88','96','25','31','0','wall'), box('0','96','30','54','0','wall'), box('60','96','30','54','0','12'))
c(box('84-8.75','84+8.75','25-8.9','25-1','-1','20'))
for Y in JACKS: c(cyl('z',Y,'25+split','-1','20','neck_d'), cyl('z',Y,'25+split','1.4','20','11'))
c(box('17-5.1','17+5.1','33+1','33+5.7','-1','20'), box('17-6.8','17+6.8','33-0.6','33-split+0.1','1.2','20'), box('39.45-8.9','39.45+8.9','33+1','33+17.9','-1','20'))
for X,d in(('66','2.7'),('72','2.8'),('78','2.9')): c(cyl('z',X,'49','2','20',d))
for X,d in(('66','5.4'),('75','5.5'),('84','5.6')): c(hexa(X,'40',d,'9','20'), cyl('z',X,'40','-1','20','m3_clear'))
c(cyl('z','90','49','-1','20','m3_clear'), hexa('90','49','nut_press','4','4+nut_slot_h'), box('90','100','49-nut_slot/2','49+nut_slot/2','4','4+nut_slot_h'))
c(*stepped('90','49','nut_press','m3_clear','4+nut_slot_h','+'))
TEST2=F
# the window, for looking at only
F=[]; a(box('scr_x-37','scr_x+37','scr_y-14','scr_y+14','front_in+win_t-2','front_in+win_t')); WINDOW=F

# Screws and nuts for the assembly. Z0 is under the head, or the nut's face. Nuts are at their largest, 5.5 x 2.4
def screw(L): return [('add',cyl('z','0','0','0',L,'3')),('add',cyl('z','0','0','-3','0','5.5')),('cut',hexa('0','0','2.5','-4','-1.5'))]
NUT=[('add',hexa('0','0','5.5','0','2.4')),('cut',cyl('z','0','0','-1','3','3'))]

PARTS=dict([('front',FRONT),('back-cover',COVER),('button-cap',BUTTON),('button-seal-tpu',SEAL),('button-cap-no-seal',BUTTON2),('light-pipe',PIPE),('screen-frame',FRAME),('stand-leg',LEG),
 ('wall-plate',PLATE),('fit-test-front',TEST1),('fit-test-jacks-and-nuts',TEST2),('window',WINDOW),
 ('screw-m3x12',screw('12')),('screw-m3x16',screw('16')),('nut-m3',NUT)])
def values():
    v={}
    for k,(e,_) in P.items(): v[k]=eval(e,{},v)
    return v
