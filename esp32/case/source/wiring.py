W,H=1600,1150
pins=[(1,'White / orange','#f08a24',1,'4-wire fan speed control','Fan PWM (blue)','fanopt'),(2,'Orange','#f08a24',0,'Unused','','none'),(3,'White / green','#2f9e44',1,'Servo +5V','Servo + (red)','servo'),
(4,'Blue','#2b6fd6',0,'Blower ground','Blower \u2212 (black)','fan'),(5,'White / blue','#2b6fd6',1,'Blower +, 5 to 12V','Blower + (red, or yellow on 4-wire)','fan'),(6,'Green','#2f9e44',0,'Servo signal','Servo signal (orange or white)','servo'),
(7,'White / brown','#8a5a33',1,'Blower speed signal','Fan tach (yellow, or green on 4-wire)','fanopt'),(8,'Brown','#8a5a33',0,'Servo ground','Servo \u2212 (brown or black)','servo')]
o=[]; t=lambda x,y,s,z=20,w=400,a='start',c='#1c1c1e':o.append(f'<text x="{x}" y="{y}" font-size="{z}" font-weight="{w}" text-anchor="{a}" fill="{c}">{s}</text>')
def wire(x0,x1,y,col,striped,wid=12,dash=''):
    o.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="#555" stroke-width="{wid+2}"/>')
    o.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{"#fff" if striped else col}" stroke-width="{wid}"/>')
    if striped: o.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{col}" stroke-width="{wid}" stroke-dasharray="16 16"/>')
t(60,62,'HeaterMeter ESP32: blower cable wiring, T568B',34,700)
t(60,96,'Straight-through cable: both ends are T568B. This is a damper port, not Ethernet. Never plug it into a router, switch or computer.',20,400,c='#444')
# plug
o.append('<rect x="60" y="150" width="250" height="250" rx="10" fill="#eef1f5" stroke="#555" stroke-width="2"/>')
for i,(n,name,col,s,*_) in enumerate(pins):
    x=83+i*29
    o.append(f'<rect x="{x-7}" y="160" width="14" height="52" fill="#e3b341" stroke="#8a6d1a"/>')
    o.append(f'<rect x="{x-8}" y="218" width="16" height="170" fill="{"#fff" if s else col}" stroke="#555"/>')
    if s: [o.append(f'<rect x="{x-7}" y="{y}" width="14" height="14" fill="{col}"/>') for y in range(224,380,28)]
    t(x,142,n,18,700,'middle')
t(60,430,'Plug, gold contacts toward you,',18,600); t(60,454,'cable going down, clip behind.',18); t(60,478,'Pin 1 is on the left.',18)
# table
X=[370,420,720,1050]; y0=190
for x,s in zip((370,455,760,1080),('Pin','Wire, T568B','At the HeaterMeter','At the blower end')): t(x,160,s,20,700)
o.append('<line x1="365" y1="172" x2="1545" y2="172" stroke="#999"/>')
for i,(n,name,col,s,f,to,k) in enumerate(pins):
    y=y0+i*37
    if k=='fan': o.append(f'<rect x="362" y="{y-3}" width="1186" height="34" rx="6" fill="#fff3c4"/>')
    t(374,y+21,n,20,700); wire(405,445,y+14,col,s,10); t(458,y+21,name,19)
    d='#888' if k=='none' else '#1c1c1e'; t(760,y+21,f,19,600 if k=='fan' else 400,c=d); t(1080,y+21,to or 'Leave open',19,600 if k=='fan' else 400,c=d)
t(370,508,'Yellow rows are all that a 2-wire blower needs. Watch out: the striped wire is + and the solid blue wire is ground.',19,600)
# diagram
top=560
o.append(f'<rect x="60" y="{top}" width="210" height="440" rx="14" fill="#3a3d42"/>'); t(165,top+36,'HeaterMeter',22,700,'middle','#fff'); t(165,top+62,'RJ45, marked DAMPER',16,400,'middle','#ddd')
o.append(f'<rect x="1150" y="{top}" width="390" height="250" rx="14" fill="#e9eef5" stroke="#555"/>'); t(1345,top+34,'Blower',22,700,'middle')
o.append(f'<rect x="1150" y="{top+275}" width="390" height="165" rx="14" fill="#f3efe8" stroke="#555"/>'); t(1345,top+305,'Servo, only if your damper has one',20,700,'middle')
rows=[(5,top+75,'Blower +','all blowers'),(4,top+120,'Blower \u2212','all blowers'),(7,top+165,'Tach','3 and 4-wire only'),(1,top+210,'PWM','4-wire only, off in version 1'),(3,top+335,'Servo + 5V',''),(6,top+375,'Servo signal',''),(8,top+415,'Servo \u2212','')]
for n,y,lab,note in rows:
    p=pins[n-1]; wire(270,1150,y,p[2],p[3]); o.append(f'<circle cx="270" cy="{y}" r="15" fill="#fff" stroke="#333" stroke-width="2"/>'); t(270,y+6,n,17,700,'middle')
    o.append(f'<rect x="600" y="{y-15}" width="230" height="30" rx="6" fill="#fff" stroke="#bbb"/>'); t(715,y+6,f'{n}: {p[1]}',18,600,'middle')
    o.append(f'<circle cx="1150" cy="{y}" r="8" fill="#333"/>'); t(1170,y+6,lab,19,700); 
    if note: t(1290,y+6,note,17,c='#444')
o.append(f'<line x1="270" y1="{top+255}" x2="1150" y2="{top+255}" stroke="#aaa" stroke-dasharray="4 6"/>'); t(715,top+282,'Pin 2, orange: not connected',17,400,'middle','#666')
t(60,1040,'Blower lead colors differ between makers, so go by the blower\u2019s own label or datasheet. Blower: 12V, 1.2A average at most.',17)
t(60,1118,'Cable: unshielded (UTP), pure copper, 24 AWG or thicker, not copper-clad aluminum. If yours is shielded, leave the shield unconnected at the blower end.',17,600)
t(60,1066,'Older HeaterMeter dampers join the servo ground to pin 4 instead of pin 8. They still work, because the board joins pins 4 and 8. Dampers with an RDTC thermocouple board are not supported.',17)
t(60,1092,'Draft board Rev D, not built or tested yet. Before plugging in a blower, measure pin 5 (+) against pin 4 (\u2212) with a meter: 5 to 12V when the blower should run.',17)
open('wiring.svg','w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Liberation Sans, Arial, sans-serif"><rect width="{W}" height="{H}" fill="#fff"/>'+''.join(o)+'</svg>')
