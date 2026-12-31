"""Signal, power, EMC and ESD numbers from the real copper (geo.json made by dump.py, with tracks). Estimates by formula, not a field solver."""
import json,math,sys
g=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'geo.json')); T=g['tracks']; V=g['vias']; P=g['pads']
H1=.21; ER=4.3
def z0(w,h=H1,t=.035): e=(ER+1)/2+(ER-1)/2/math.sqrt(1+12*h/w); return 87/math.sqrt(ER+1.41)*math.log(5.98*h/(.8*w+t)),math.sqrt(e)/.2998   # ohm, ps/mm
bad=0
def row(what,v,u,hi=None,lo=None,note=''):
    global bad; ok=(hi is None or v<=hi) and (lo is None or v>=lo); bad+=not ok
    lim=('' if lo is None else f'min {lo:g} ')+('' if hi is None else f'max {hi:g}'); print(f"{('ok  ' if ok else 'FAIL') if lim else 'info'} {what:74s} {v:9.3f} {u:5s} {lim:10s} {note}")
L={}
for n,x1,y1,x2,y2,w,l in T: L.setdefault(n,[0,0])[0 if l==0 else 1]+=math.hypot(x2-x1,y2-y1)
POW={'GND','V15','VIN','VIN_RAW','VBUS','5V_RAW','+5V','+3V3','BLW_RAW','BLOWER+','SERVO_5V','CABLE_GND','SW5','SWB','Q1_OUT','5V_FUSED','SERVO_FUSED','PD_DRAIN'}
Z,tp=z0(.2); print(f'0.2mm track over ground: about {Z:.0f} ohm, {tp*100/1000:.2f} ns per 100mm, {tp/Z*100:.1f} pF per 100mm\n')
print('1. Digital signals: a track matters as a transmission line once it is longer than a sixth of the edge')
EDGE={'SCL':(20,'I2C, slowed by its pull-ups'),'SDA':(20,'I2C')}
for n in sorted((k for k in L if k not in POW),key=lambda k:-sum(L[k]))[:12]:
    t=sum(L[n]); print(f'     {n:14s} {t:6.1f} mm, {L[n][1]:5.1f} on the back')
for n,tr,note in (('SCL',20,'I2C, open drain'),('SDA',20,'I2C, open drain'),('HEARTBEAT',4,'ESP32 pin, about 4ns edges assumed'),('SERVO_PWM',4,'same'),('BLW_ON',6,'HC logic, about 6ns')):
    if n in L: row(f'{n}: length against a sixth of its edge',sum(L[n])/(tr*1000/tp/6),'x',hi=1,note=f'{sum(L[n]):.0f}mm. {note}')
for n in('SCL','SDA'):
    if n in L: c=sum(L[n])*tp/Z+4*10+15; row(f'{n}: rise time with its pull-up, 0.8473RC',.8473*4.7e3*c*1e-3,'ns',hi=1000,note=f'{c:.0f}pF counted, 100kHz limit')
print('\n2. Crosstalk: noisy tracks beside quiet ones on the same side')
NOISY={'SW5','SWB','BOOT5','BOOTB','HEARTBEAT','SERVO_PWM','SERVO_BUF','SERVO_OUT','FAN_PWM','FAN_PWM_OUT','FAN_GATE','VSET_PWM','BUZZER','SCL','SDA','SCL_5V','SDA_5V','PANEL_SCL','PANEL_SDA','TACH','TACH_IN'}
QUIET=[n for n in L if any(k in n for k in('_ADC','_JACK','TC_','CJ','VSET_FILT','FBB','FB5','COMP','CSS','ILIM','OVP','VSW_SENSE'))]
res=[]
for q in QUIET:
    for n in NOISY&set(L):
        par=0; mind=99
        for a in (t for t in T if t[0]==q):
            k=max(1,int(math.hypot(a[3]-a[1],a[4]-a[2])/.5))
            for i in range(k):
                x=a[1]+(a[3]-a[1])*(i+.5)/k; y=a[2]+(a[4]-a[2])*(i+.5)/k
                for b in (t for t in T if t[0]==n and t[6]==a[6]):
                    X,Y=b[3]-b[1],b[4]-b[2]; LL=X*X+Y*Y; s=min(1,max(0,((x-b[1])*X+(y-b[2])*Y)/LL)) if LL else 0; d=math.hypot(x-b[1]-s*X,y-b[2]-s*Y); mind=min(mind,d)
                    if d<1: par+=math.hypot(a[3]-a[1],a[4]-a[2])/k; break
        if mind<2: res.append((par,mind,q,n))
for par,d,q,n in sorted(res,reverse=True)[:14]: print(f'     {q:12s} beside {n:12s} {par:5.1f} mm within 1mm, nearest {d:.2f} mm (centre to centre)')
print('\n3. ESD: from each cable pin to its protection, and on to the chip')
for s,d,name in(('J2.7','D13.1','fan speed'),('J2.1','D10.1','fan PWM'),('J2.2','D11.1','spare pin 2'),('J2.6','D12.1','servo signal'),('J2.3','D16.1','servo 5V'),('J2.5','D7.1','blower'),('J3.2','D21.1','pit thermistor'),('J4.2','D22.1','food 1'),('J5.2','D23.1','food 2'),('J6.2','D24.1','food 3'),('J7.1','D25.1','thermocouple +'),('J7.2','D26.1','thermocouple -'),('J1.A4','D1.4','USB power'),('J1.A5','D28.1','USB CC1'),('J1.B5','D28.2','USB CC2')):
    f=lambda k:next(((x,y,n) for r,p,n,x,y,_ in P if f'{r}.{p}'==k),None); a,b=f(s),f(d)
    if not a or not b: print('?',s,d); continue
    nv=min([math.hypot(x-gx,y-gy) for r,p,n,gx,gy,_ in P if r==d.split('.')[0] and n in('GND','CABLE_GND') for m,x,y,_,_ in V if m==n]+[9]); row(f'{name}: {s} to {d}, straight line',math.hypot(a[0]-b[0],a[1]-b[1]),'mm',hi=16,note=f'nearest ground hole to the part {nv:.1f}mm')
print('\n4. Radiation from the converters, first 30MHz to 230MHz harmonics')
for k,A in(('U1',64e-6),('U3',64e-6)):    # loop of the current and its image in the ground plane. The plane is 0.21mm down, but the parts carry the current about 1mm above it
    h=1e-3; per=.032; Aeff=per*h; I=1.9; f0=570e3; tr=8e-9; D=.4; worst=-99
    for m in range(53,404):
        f=m*f0; env=2*I*D*min(1,1/(math.pi*D*m))*min(1,1/(math.pi*f*tr)); E=1.316e-14*env*f*f*Aeff/3*2   # small loop, 3m, over a reflecting floor
        dB=20*math.log10(E*1e6); lim=40 if f<230e6 else 47
        if dB-lim>worst: worst=dB-lim; ff=f/1e6
    row(f'{k} input loop at 3m, against the FCC class B line (40dBuV/m)',worst,'dB',hi=-6,note=f'worst at {ff:.0f}MHz')
print(f'\n{bad} outside the limits')
