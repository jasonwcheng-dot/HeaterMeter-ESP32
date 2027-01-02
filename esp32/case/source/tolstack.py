"""Tolerance stacks for the case. Worst case, root-sum-square (3 sigma) .
Board-side sizes come from the board's 3D model and CASE.md, case sizes from spec.py. Tolerances marked ~ are assumptions."""
import spec, math
V=spec.values()
FDM,BIG,FLAT=.20,.30,.15     # ~ printed: feature position, across the whole case, height in Z
PCBE,PCBT,PCBH,SEAT,FLOAT=.20,.16,.08,.15,.10   # board edge, thickness 10%, hole position, how a part sits after soldering ~, 3.0 screw in a 3.2 hole
side=[('boss position, printed',FDM),('board moves on its screws',FLOAT),('board hole position',PCBH),('40C warmer, PETG grows more than the board',.10)]
up=[('boss height, printed',FDM),('board thickness',PCBT),('part sits high or low',SEAT)]
S=[ # name, nominal gap, contributors, what it means if it closes
 ('Board edge to side wall',V['gap'],side+[('board edge',PCBE/2),('inside width of the case, per side',BIG/2)],'board rubs the wall, file it'),
 ('Probe jack neck in its hole, up and down',(V['neck_d']-4)/2,side+[('jack on the board',SEAT),('hole size',.1)],'neck touches the hole'),
 ('Probe jack neck in its hole, front to back',(V['neck_d']-4)/2,up+[('joint height',FLAT),('hole size',.1)],'neck touches, cover stays open'),
 ('RJ45 jack, each side',8.9-16.5/2,side+[('jack on the board',SEAT),('jack width',.1),('opening size',.1)],'file the opening'),
 ('RJ45 jack, behind',17.9-17.1,up+[('jack height',.2),('opening depth',FLAT)],'cover stays open'),
 ('USB-C jack, each side',5.1-4.5,side+[('jack on the board',.1),('opening size',.1)],'file the opening'),
 ('USB-C jack to the tongue behind it',5.7-5.04,up+[('tongue height',FLAT)],'cover stays open'),
 ('USB-C plug body (12.35 wide at most) in its recess',6.8-12.35/2,side+[('jack on the board',.1),('recess size',.1)],'plug stops short'),
 ('Thermocouple socket, each side',8.75-8.1,side+[('socket on the board',SEAT),('opening size',.1)],'file the opening'),
 ('Thermocouple socket, behind (socket height is an estimate)',8.9-8.1,up+[('socket height ~',.3),('opening depth',FLAT)],'cover stays open'),
 ('Button: free play, switch to seal to cap to wall',(V['tube_z']+.1-V['seal_t']-7.39)+.7,[('seal thickness',.1),('boss height, printed',FDM),('cap length, printed',FLAT),('switch height',.2),('switch sits high',SEAT)],'button held down'),
 ('Button cap in its hole, per side',V['btn_air'],[('cap size',.1),('hole size',.1)],'cap sticks'),
 ('Button cap still proud at the click',V['btn_up']-(V['tube_z']+.1-V['seal_t']-7.39)-.25,[('seal thickness',.1),('boss height, printed',FDM),('cap length, printed',FLAT),('front wall thickness',.1),('switch height',.2),('switch sits high',SEAT)],'finger bottoms out first'),
 ('Screen to window (screen height is an estimate)',V['front_in']+V['win_t']-2-16.69,[('boss height, printed',FDM),('recess depth',.1),('window thickness',.2),('standoffs',.1),('screen circuit board',PCBT),('screen height ~',.5)],'window lifts off its glue'),
 ('Screen to no-window frame (estimate)',V['front_in']-.3-16.6,[('boss height, printed',FDM),('frame thickness',.1),('standoffs',.1),('screen circuit board',PCBT),('screen height ~',.5)],'sand the frame'),
 ('Screen opening beyond the visible area, each side',(V['see_w']-64.5)/2,side+[('screen on its standoffs',.3),('opening size',.1)],'edge of the picture hidden'),
 ('Overlap of the two halves',V['fit'],[('skin thickness, printed',.1),('tongue thickness, printed',.1),('relative size of the halves, per side',.1)],'tight, sand it'),
 ('Cover screw past its nut (M3 x 16)',16-(V['nut_z']+2.4-V['cov_seat']),[('seat and nut face heights',.2),('screw length',.35),('nut height',.13)],'nut not fully threaded'),
 ('Stand and wall plate screws past their nuts (M3 x 12)',12-(4.6+2.8+.6+2.4),[('leg and wall thickness',.3),('screw length',.35),('nut height',.13)],'nut not fully threaded'),
 ('Board screw to the bottom of its hole (M3 x 12)',13-(12-1.6),[('board thickness',PCBT),('screw length',.35),('hole depth',.2)],'screw bottoms out'),
 ('Back nut pads to the nearest part',1.21,up+[('pad height',FLAT),('part height',.3)],'pad presses on a part'),
 ('ESP32 board to the back wall',V['back_room']-15.8,up+[('sockets and pins',.3),('back wall height',FLAT)],'back presses on the ESP32 board'),
 ('USB-C jack face outside the floor of its recess',2.51-1.8,[('boss position, printed',FDM),('board moves on its screws',FLOAT),('board edge',PCBE/2),('jack on the board',.1),('inside width, per side',BIG/2),('recess depth',.1)],'plug stops short'),
 ('Nut in its slot, total',V['nut_slot']-5.5,[('slot width',.15),('nut width, 5.32 to 5.5',0)],'press harder, or open the slot'),
 ('Cover screws through both halves',.4,[('screw positions, printed',FDM),('halves shift on the overlap',V['fit'])],'screw rubs'),
 ('Stand and wall plate holes, over 75mm',.4,[('hole spacing, cover',FDM),('hole spacing, leg or plate',FDM)],'screw rubs'),
 ('Probe jack thread left for its nut',123.31-(V['x1']+1.4)-1.0,side+[('board edge',.1),('wall thickness',.1),('neck length',.2),('inside width, per side',BIG/2)],'less than 1mm of thread'),
]
def rows():
    for n,g,c,w in S:
        q=[q for _,q in c]; wc=sum(q); rss=math.sqrt(sum(x*x for x in q)); yield n,g,wc,rss,g-wc,g-rss,w
if __name__=='__main__':
    print('| Gap | As drawn | Worst case | Likely (3 sigma) | Left at worst | Left, likely | If it closes |\n|---|---|---|---|---|---|---|')
    for n,g,wc,rss,a,b,w in rows(): print(f'| {n} | {g:.2f} | ±{wc:.2f} | ±{rss:.2f} | {a:+.2f} | {b:+.2f} | {w} |')
