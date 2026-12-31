"""Board temperature with the real copper: 4 layers, 0.25mm cells, conduction in copper and FR4, holes and vias, air on both faces."""
import json,sys,numpy as np,scipy.sparse as sp,pyamg
from matplotlib.path import Path
import os
g=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'geo.json')); S=float(os.environ.get('S','.25')); H,W=int(122.5/S)+1,int(119.5/S)+1
h=float(os.environ.get('AIRFLOW','10'))   # W/m2K per face, natural convection and radiation together
k=390.; kf=.3; kx=.8; IN=float(os.environ.get('INNER','30'))*1e-6; t=[35e-6,IN,IN,35e-6]   # 30 = 1oz inner copper, 15.2 = 0.5oz
z=[.21e-3,1.18e-3,.21e-3]; fr=[.105e-3,.695e-3,.695e-3,.105e-3]
M=np.zeros((4,H,W),np.int32); ids={}
for n,l,o,hs in g['poly']:
    i=ids.setdefault(n,len(ids)+1); a=np.array(o); x0,x1=max(0,int(a[:,0].min()/S)-1),min(W,int(a[:,0].max()/S)+2); y0,y1=max(0,int(a[:,1].min()/S)-1),min(H,int(a[:,1].max()/S)+2)
    X,Y=np.meshgrid(np.arange(x0,x1)*S,np.arange(y0,y1)*S); P=np.c_[X.ravel(),Y.ravel()]; q=Path(a).contains_points(P)
    for r in hs: q&=~Path(r).contains_points(P)
    M[l,y0:y1,x0:x1][q.reshape(X.shape)]=i
N=4*H*W; idx=np.arange(N).reshape(4,H,W); R,C,V=[],[],[]
def link(a,b,c): a,b,c=a.ravel(),b.ravel(),c.ravel(); R.extend([a,b,a,b]); C.extend([b,a,a,b]); V.extend([-c,-c,c,c])
for l in range(4):
    for A,B,ma,mb in((idx[l][:,:-1],idx[l][:,1:],M[l][:,:-1],M[l][:,1:]),(idx[l][:-1],idx[l][1:],M[l][:-1],M[l][1:])): link(A,B,np.where((ma==mb)&(ma>0),k*t[l],0)+kx*fr[l])
a=(S*1e-3)**2
for l in range(3): link(idx[l],idx[l+1],np.full((H,W),kf*a/z[l]))
hol=[(x,y,d) for _,x,y,d,_ in g['vias']]+[(x,y,d) for *_,x,y,d in g['pads'] if d>0]
for x,y,d in hol:
    i,j=min(H-1,int(round(y/S))),min(W-1,int(round(x/S))); ar=np.pi*d*.02e-6*1e0
    for l in range(3): link(idx[l,i,j:j+1],idx[l+1,i,j:j+1],np.array([k*ar/z[l]]))
d=np.zeros(N); d[idx[0].ravel()]=h*a; d[idx[3].ravel()]=h*a
sc=float(os.environ.get('SCREEN','3')); d[idx[3,int(80.5/S):int(117/S),int(19.5/S):int(100/S)].ravel()]=min(h,sc)*a   # the screen covers this part of the user's side, 6mm away
A=sp.coo_matrix((np.concatenate(V),(np.concatenate(R),np.concatenate(C))),shape=(N,N)).tocsr()+sp.diags(d); ml=pyamg.smoothed_aggregation_solver(A,max_coarse=500)
pads={}
for r,p,n,x,y,dr in g['pads']: pads.setdefault(r,[]).append((p,x,y))
K=int(.8/S)
def run(P):
    b=np.zeros(N)
    for (r,ps),w in P.items():
        L=[(x,y) for p,x,y in pads[r] if ps is None or p in ps]
        for x,y in L:
            i,j=int(round(y/S)),int(round(x/S)); b[idx[0,i-K:i+K+1,j-K:j+K+1].ravel()]+=w/len(L)/(2*K+1)**2
    return ml.solve(b,tol=1e-6,accel='cg').reshape(4,H,W)
def at(T,r,ps=None): L=[T[0,int(round(y/S)),int(round(x/S))] for p,x,y in pads[r] if ps is None or p in ps]; return max(L)
AIR=65.   # air in the case
# watts from calcs.py, at 1.5A blower and 0.75A of 5V load, and with a stalled servo and the blower at its fuse limit
ST={'U1':.20,'U3':.60,'U2':.01,'U4':.29,'U7':.01,'L1':.17,'L2':.29,'D5':.09,'D14':.14,'U12':.08,'Q1':.10,'F1':.06,'R200':.11,'U11':.6}   # U11: the whole ESP32 board, assumed to heat this one through its pins
WO={'U1':.83,'U3':.87,'U2':.07,'U4':.49,'U7':.15,'L1':.44,'L2':.36,'D5':.37,'D14':.53,'U12':.26,'Q1':.18,'F1':.14,'R200':.45,'U11':.6}
d4=(.205,.75); d6=(.41,.56)
LEAK=float(os.environ.get('LEAK','10'))   # mA at 125C. The sheet's maximum is 30mA at 60V. 10mA at our 15V is assumed
def leak(v,d,t): return v*d*LEAK*1e-3*2**((min(t,200)-125)/12)
JL=dict(D4=2,D6=2,U1=8,U3=8,U2=8,U4=8,U7=8,U12=6,D5=20,D14=20)   # C/W from chip to its pad: assumed from similar parts
pin=lambda r: ('9',) if r in('U1','U2','U3','U4','U7') else ('1',) if r[0]=='D' else None
def solve(P0,cond,name):
    P=dict(P0); P.update(cond); T={}
    for it in range(4):
        F=run({(r,pin(r)):w for r,w in P.items()}); T={r:AIR+at(F,r,pin(r))+JL.get(r,0)*w for r,w in P.items()}
        P.update({r:cond[r]+leak(15,d,T[r]) for r,d in(('D4',.35),('D6',.5))})
    print(name,'board hottest %.0fC, probe area %.0fC, coolest %.0fC;'%(AIR+F.max(),AIR+F[0,int(76/S),int(105/S)],AIR+F.min()),' '.join(f'{r} {t:.0f}C' for r,t in sorted(T.items(),key=lambda z:-z[1])[:8]))
solve(ST,dict(D4=d4[0],D6=d6[0]),'steady, 1.5A blower:'); solve(WO,dict(D4=d4[1],D6=d6[1]),'servo stalled and blower at its fuse limit:')
