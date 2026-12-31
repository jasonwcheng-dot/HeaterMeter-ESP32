"""Resistance, voltage drop and heat of every power path, solved on the real copper at about 85C (0.2mm cells, four layers, holes).
   python3 power.py   Reads geo.json. About a minute. Needs numpy, scipy and matplotlib."""
import json,sys,numpy as np
from matplotlib.path import Path
from scipy.sparse import coo_matrix; from scipy.sparse.linalg import spsolve
g=json.load(open('geo.json')); S=.2; H,W=int(122.5/S)+1,int(119.5/S)+1; HOT=1.24  # copper at about 85C
import os; IN=float(os.environ.get('INNER','30'))*1e-6   # inner copper: 30 = 1oz, 15.2 = 0.5oz
RS=[1.72e-8/35e-6*HOT,1.72e-8/IN*HOT,1.72e-8/IN*HOT,1.72e-8/35e-6*HOT]
def mask(net,l):
    m=np.zeros((H,W),bool)
    for n,k,o,hs in g['poly']:
        if n!=net or k!=l: continue
        a=np.array(o); x0,x1=max(0,int(a[:,0].min()/S)-1),min(W,int(a[:,0].max()/S)+2); y0,y1=max(0,int(a[:,1].min()/S)-1),min(H,int(a[:,1].max()/S)+2)
        X,Y=np.meshgrid(np.arange(x0,x1)*S,np.arange(y0,y1)*S); P=np.c_[X.ravel(),Y.ravel()]; q=Path(a).contains_points(P)
        for h in hs: q&=~Path(h).contains_points(P)
        m[y0:y1,x0:x1]|=q.reshape(X.shape)
    return m
def solve(net,src,dst,I,lab=''):
    M=[mask(net,l) for l in range(4)]; idx=[-np.ones((H,W),int) for _ in M]; n=0
    for l in range(4): k=M[l].sum(); idx[l][M[l]]=np.arange(n,n+k); n+=k
    R,C,V=[],[],[]
    def link(a,b,c): R.extend([a,b,a,b]); C.extend([b,a,a,b]); V.extend([-c,-c,c,c])
    E=[]
    for l in range(4):
        c=1/RS[l]
        for A,B,d in((idx[l][:,:-1],idx[l][:,1:],0),(idx[l][:-1],idx[l][1:],1)):
            k=(A>=0)&(B>=0); a,b=A[k],B[k]; E.append((l,d,a,b,c)); R+=[a,b,a,b]; C+=[b,a,a,b]; V+=[-c*np.ones(len(a))]*2+[c*np.ones(len(a))]*2
    r_,c_,v_=[],[],[]
    pins=[(x,y,.8 if d==0 else d,None) for _,x,y,d,_ in [v for v in g['vias'] if v[0]==net]]; barrels=[(x,y,d) for nn,x,y,d,_ in g['vias'] if nn==net]+[(x,y,d) for r,p,nn,x,y,d in g['pads'] if nn==net and d>0]
    vi=[]
    for x,y,d in barrels:
        ls=[]
        for l in range(4):
            yy,xx=int(round(y/S)),int(round(x/S)); w=int(d/S)+2; sub=idx[l][max(0,yy-w):yy+w+1,max(0,xx-w):xx+w+1]; YY,XX=np.mgrid[max(0,yy-w):max(0,yy-w)+sub.shape[0],max(0,xx-w):max(0,xx-w)+sub.shape[1]]; dd=np.hypot(YY*S-y,XX*S-x); dd[sub<0]=9; 
            if dd.min()<d/2+.35: k=(dd<=max(d/2+.12,dd.min()+1e-6)); ls.append((l,sub[k]))
        z=[0,.21,1.39,1.6]; area=np.pi*d*.02
        for (a,na),(b,nb) in zip(ls,ls[1:]):
            res=1.72e-8*HOT*(z[b]-z[a])*1e-3/(area*1e-6); vi.append((x,y,len(r_),na,nb,1/res))
            for i in range(max(len(na),len(nb))): p,q=na[i%len(na)],nb[i%len(nb)]; c=1/res/max(len(na),len(nb)); r_+=[p,q,p,q]; c_+=[q,p,p,q]; v_+=[-c,-c,c,c]
    A=coo_matrix((np.concatenate(V+[np.array(v_)]),(np.concatenate(R+[np.array(r_,int)]),np.concatenate(C+[np.array(c_,int)]))),shape=(n,n)).tocsr()
    def pad(names):
        o=[]
        for r,p,nn,x,y,d in g['pads']:
            if f'{r}.{p}' in names:
                assert nn==net,(r,p,nn); 
                for l in ([0] if d==0 else range(4)):
                    yy,xx=int(round(y/S)),int(round(x/S)); s=idx[l][yy-2:yy+3,xx-2:xx+3]; o+=list(s[s>=0]); 
                    if d>0:
                        w=int(d/2/S)+2; s=idx[l][max(0,yy-w):yy+w+1,max(0,xx-w):xx+w+1]; YY,XX=np.mgrid[max(0,yy-w):max(0,yy-w)+s.shape[0],max(0,xx-w):max(0,xx-w)+s.shape[1]]; o+=list(s[(s>=0)&(np.hypot(YY*S-y,XX*S-x)<d/2+.15)])
        return np.unique(o)
    s,t=pad(src),pad(dst); fix=np.concatenate([s,t]); val=np.concatenate([np.ones(len(s)),np.zeros(len(t))]); fr=np.ones(n,bool); fr[fix]=0
    from scipy.sparse.csgraph import connected_components
    _,cc=connected_components(A); ok=np.isin(cc,cc[t]); fr&=ok; assert np.isin(cc[s],cc[t]).all(),net
    x=np.zeros(n); x[fix]=val; x[fr]=spsolve(A[fr][:,fr],-A[fr][:,fix]@val); cur=(A@x)[s].sum(); x*=I/cur; Rr=1/cur
    J=[0]*4; mx=[None]*4; far=np.ones(n,bool)
    for l,d,a,b,c in E:
        i=abs(x[a]-x[b])*c/S   # A per mm of width
        # idle copper is left out, and so is the last half percent: corners at the pads
        j=np.percentile(i[i>.1*i.max()],99.5) if (i>0).any() else 0; J[l]=max(J[l],j)
    vm=max([abs(x[na].mean()-x[nb].mean())*c for *_,na,nb,c in vi]+[0])
    print(f"{lab or net:44s} {I:.1f}A {Rr*1e3:6.1f} mOhm {Rr*I*1e3:6.1f} mV {Rr*I*I*1e3:6.0f} mW  A/mm F {J[0]:.2f} In1 {J[1]:.2f} In2 {J[2]:.2f} B {J[3]:.2f}  via {vm:.2f}A",flush=True); return x,idx,M
CASES=[('VBUS',['J1.A4','J1.A9','J1.B4','J1.B9'],['U12.32','U12.23'],3),('VIN_RAW',['U12.20'],['F1.1'],3),('VIN',['F1.2'],['Q1.3'],3),('Q1_OUT',['Q1.2'],['L3.1'],3),('V15',['L3.2'],['U3.2'],2),('V15',['L3.2'],['U1.2'],1.5),
('5V_RAW',['L1.2'],['U2.4'],2),('5V_RAW',['L1.2'],['U7.4'],1),('5V_FUSED',['U2.5'],['D5.2'],1.2),('+5V',['D5.1'],['U11.21'],1.2),('BLW_RAW',['L2.2'],['U4.4'],2),('BLOWER+',['U4.5'],['J2.5'],2),('CABLE_GND',['J2.4','J2.8'],['R200.1'],2),('GND',['R200.2'],['D6.2','C16.2'],2),('GND',['C48.2'],['J1.A1','J1.A12','J1.B1','J1.B12'],3),
('SERVO_FUSED',['U7.5'],['D14.2'],1),('SERVO_5V',['D14.1'],['J2.3'],1),('+3V3',['U11.1','U11.2'],['U8.14'] if 0 else ['U5.16'],.5),('RJ45_SPARE',['R201.2'],['J2.2'],1.5),('SW5',['U1.8'],['L1.1'],2.5),('SWB',['U3.8'],['L2.1'],2.5)]
def one(c):
    import io,contextlib
    f=io.StringIO()
    with contextlib.redirect_stdout(f):
        try: solve(*c,lab=f'{c[0]} {c[1][0]} to {c[2][0]}')
        except Exception as e: print(c[0],c[1],'ERR',repr(e)[:120])
    return f.getvalue()
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p:
        for s in p.imap(one,CASES,chunksize=1): print(s,end='',flush=True)
