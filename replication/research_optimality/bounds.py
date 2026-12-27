"""Global R&D response for the four delayed-adoption experiments.
Input npz files at c28b5a15d5b4971a7d8655feb49a26306583494b.
All inequalities use Arb, with floats for guesses, subdivisions and display.
"""
import math, hashlib, os
from pathlib import Path
import numpy as np
from flint import arb as A, ctx
if not __debug__: raise RuntimeError("Do not use python -O")
ctx.prec=int(os.environ.get('RESEARCH_PREC','112'))
assert ctx.prec>=112
refinement=int(os.environ.get('RESEARCH_FINE','1'))
assert refinement in (1,2)
ROOT=Path(__file__).resolve().parent
def rng(lo,hi):
    return A(lo).union(A(hi))
def out(a,b):
    return rng(a.lower(),b.upper())
def pr(*x):
    print(*x,flush=True)
a=A('.33'); xi=w=A('.1'); H=A('.013'); d=A('1.8'); h1=A('.8')
eta=A('.2'); rho0=A('.05')
norm=(1-a)*(a/A('.10'))**(a/(1-a))
cap=A('1.1')/(norm*(1-a)*w**3)
z0=1/(1-w+w/xi.root(9))**9
b0=A('.5')/(norm*w*(z0/xi)**(10/A(9)))
assert A('1360.99')<cap<1361 and A('.4277')<b0<A('.4278')
# sigma, chi, T, m(T), early speed bounds, lower B(T), early curvature bound, max negative slope, lower and upper shooting seeds
cases={
 'A1':('0.90','1.5','1.2','42','.400','.435','1.08','.18','.005','.4165','.4178'),
 'A2':('0.90','7.5','.30','42','.43','.47','1.30','4.5','.016','.454','.4552'),
 'B1':('1.50','1.5','3.2','42','.400','.44','2.40','.031','.0016','.4112','.4124'),
 'B2':('1.50','7.5','.65','25','.54','.57','3.15','.76','.019','.5535','.5575')}
def params(key):
    global case,sig,isa,s,beta,chi,T,m0,vlo,vhi,bT,curv,slow,v0l,v0r,kmax,kmin,q0,xiL,ell_min,ell_lim,theta0,logad,kinit
    case=key; isa=key[0]=='A'
    sig=cases[key][0]
    s,chi,T,m0,vlo,vhi,bT,curv,slow,v0l,v0r=map(A,cases[key])
    beta=1/s
    kmin,kmax=(A('4.5'),A('4.6')) if isa else (A('4.85'),A('5.05'))
    xiL=xi.log()
    q0=((1-a)*w).log()
    ell_min=A('.09') if isa else A('.12')
    ell_lim=A('3.1') if isa else A('12')
    theta0,logz,*_=state(A(0))
    logad=bT.log()+a*kmin.log()
    kinit=(a/A('.10')).log()/(1-a)+logz
    assert state(ell_min)[0]<logad
def state(l):
    u=l+xiL; v=(u*(1-beta)).exp()
    q=1-w+w*v
    W=w*v/q
    t=1-(-l).exp()
    b=beta+(a-beta)*W
    e=t*b
    LZ=q.log()/(1-beta)
    de=(-l).exp()*b+t*(a-beta)*(1-beta)*W*(1-W)
    dl=b+de/(1-e)
    th=beta*u-q0-(1-a)*LZ+q.log()-(1-e).log()
    return th,LZ,dl,e
def proof_static():
    # e increases to >1 in A. For B the uniform lower bound for dtheta/dell
    # uses e<=beta, W(1-W)<=1/4.
    if isa:
        assert state(A(26).log())[3]>1
    else:
        assert a-(beta-a)/4>A('.24')
    # log theta range during first period, all possible research plans
    ztop=cap.log()+a*kmax.log()
    assert state(ell_lim)[0]>ztop
    n=refinement*(4000 if isa else 9000)
    step=ell_lim/n
    peak=A(0); gmax=A(0)
    for i in range(n):
        l=rng(i*step,(i+1)*step)
        arg,Z,dl,e=state(l)
        assert e<1 and dl>0
        q=xi*l.exp()
        b2=(chi**2*((d+h1)*(a*kmax.log()-arg)).exp()*(q/dl-d*(q-xi)).max(0))
        assert chi**2*((d+h1)*(a*kmax.log()-arg)).exp()*(q/dl+(d+1)*(q-xi))<100
        peak=peak.max(b2.upper())
        if not l<ell_min:
            gmax=gmax.max((1/((1-(-l).exp())*dl)).upper())
    assert peak<curv,(peak,curv)
    # Global log sales derivative for ell >= ell_min
    if isa:
        # Beyond ell_lim, dtheta/dell >= b for e<1
        assert (1-(-ell_lim).exp())*a>A('.25')
    else:
        assert (1-(-ell_lim).exp())*A('.24')>A('.22')
    assert gmax<8,(gmax,ell_min)
    # Conservative global sales/capital bound used for B economies.
    if not isa:
        X=A(10000)*kmin
        mu=w*(w+(1-w)/(X+xi).root(3))**2
        assert (1-a)*cap*mu/(A(10)**a)<1
    assert m0*vlo>T*vhi
    assert b0**h1+h1*chi*vlo*(1-bT/cap)*T>bT**h1
    # Lemma S3 with kappa=5. C is the early cost coefficient before
    # allowing for the value of the change in efficiency at T.
    C=4*(-A('.07')*T).exp()*vlo**3
    loss=curv*T*T/4
    lam=(T/m0)*(vhi/vlo)**3*A('2.5')
    margin=(1-lam)*C-loss
    floors=dict(A1='.1489',A2='.2029',B1='.0733',B2='.4755')
    assert margin>A(floors[case])
    pr('static',case,'curvature',peak.upper(),'log sales derivative',gmax.upper(),'C',C.lower(),'loss',loss.upper(),'lambda',lam.upper(),'margin',margin.lower())
def init_hint():
    global hth,hell
    hell=np.linspace(0,3.18 if isa else 150,10001)
    be=float(beta)
    u=hell+math.log(.1)
    v=np.exp(u*(1-be))
    q=.9+.1*v
    e=(1-np.exp(-hell))*(be+(.33-be)*.1*v/q)
    hth=be*u-math.log(.067)+(1-.67/(1-be))*np.log(q)-np.log1p(-e)
def ell_hint(t):
    # Two steps in floating point. Every inverse is then checked with Arb.
    l=np.interp(t,hth,hell)
    be=float(beta)
    for _ in range(2):
        u=l-2.3025850929940455
        v=math.exp(u*(1-be)); q=.9+.1*v; W=.1*v/q; em=math.exp(-l)
        b=be+(.33-be)*W
        e=(1-em)*b
        dl=b+(em*b+(1-em)*(.33-be)*(1-be)*W*(1-W))/(1-e)
        th=be*u-math.log(.067)+(1-.67/(1-be))*math.log(q)-math.log1p(-e)
        l+=(t-th)/dl
    return float(l)
def ell(th):
    if th<theta0:return A(0)
    l=A(ell_hint(float(th)))
    err=A('2e-11')
    L=(l-err).max(0); U=l+err
    assert (L==0 or (state(L)[0]<th and state(L)[3]<1)) and state(U)[0]>th and state(U)[3]<1,(th,l)
    return out(L,U)
def invrange(th):
    return out(ell(th.lower()),ell(th.upper()))
def pieces():
    key='delayed_'+('low' if case[-1]=='1' else 'high')
    file=ROOT.parent/'data'/f'paths_{sig}.npz'
    data=np.load(file,allow_pickle=False)
    t=data[key+'_t']; c=data[key+'_c']
    assert len(t)==c.shape[1]+1 and t[0]==0 and t[-1]==(7800 if isa else 5200)
    digest=hashlib.sha256(file.read_bytes()).hexdigest()
    assert digest==('ad922e503f354bf2432a86be4bfa647332b333fc5e13cf9fdf40661d889fcbbf' if isa
                    else 'dde030bbe38d21877cb408347f48648c3a80bd994df3c3303a6a59774ab547bf')
    pr('input',file.name,key,len(t),digest)
    err=A(0)
    for i in range(len(t)-1):
        t0=A(float(t[i])); t1=A(float(t[i+1])); h=t1-t0
        assert h>0
        K,B,C,Q=([A(float(r)) for r in c[:,i,j]] for j in range(4))
        for j,pol in enumerate((K,B,C,Q)):
            orig=pol[3]
            if i==0 and j==0: pol[3]=kinit
            if i==0 and j==1: pol[3]=(b0/(cap-b0)).log()
            err=err.max(abs(pol[3]-orig).upper())
            if i<len(t)-2:
                join=A(float(c[3,i+1,j]))-val(pol,h)
                err=err.max(abs(join).upper())
                pol[2]+=join/h
        yield t0,t1,K,B,C,Q
    pr('max continuity correction',err)
    assert err<A('1e-12')
def path_pieces():
    for t0,t1,K,B,C,Q in pieces():
        # Split at T and keep a finer grid around adoption.
        # Interval bounds are relative to exact left endpoint t0.
        pts=[t0]
        if t0<T and T<t1:pts.append(T)
        pts.append(t1)
        for l,r in zip(pts,pts[1:]):
            width= .006 if float(l)<6 else (.025 if float(l)<20 else (.08 if float(l)<300 else (.3 if isa else .16)))
            n=refinement*max(1,math.ceil(float(r-l)/width))
            step=(r-l)/n
            for j in range(n):
                start=l+j*step
                z=rng(start-t0,start-t0+step)
                lk=val(K,z)
                g=grad(K,z)
                rel=val(B,z)
                euler=rho0+grad(C,z)
                # Static rate, using optimal sales at the archived b.
                th=cap.log()-(1+(-rel).exp()).log()+a*lk
                ll=invrange(th)
                lz=(1-w+w*((xiL+ll)*(1-beta)).exp()).log()/(1-beta)
                stat=a*((1-a)*(lz-lk)).exp()-A('.05')
                interest=euler.union(stat)
                yield start,step,lk,g,interest
def val(c,t):
    return ((c[0]*t+c[1])*t+c[2])*t+c[3]
def grad(c,t):
    return (3*c[0]*t+2*c[1])*t+c[2]
def flow_m(m,dt,r):
    # upper solution for m at the r lower bound
    L=r.lower()
    return (4/L+(m-4/L)*(-dt*L/4).exp()).upper()
def env():
    m=m0
    margin=A(1); gap=A(1); early=A(1); km=A(100)
    arr=[]; found=False
    rmin=A(1); rmax=A(0); tail=A(0)
    for t,dt,k,g,r in path_pieces():
        assert r>A('.045') and r<A('.11') and g>-slow
        assert k.exp()>kmin
        if isa: assert k.exp()<A('6.5')
        km=km.min(k.exp().lower())
        rmin=rmin.min(r.lower()); rmax=rmax.max(r.upper())
        gap=gap.min((r-g-H).lower())
        if not found and abs(t-T)<A('1e-22'):
            found=True
        if not found:
            assert k.exp()<kmax and r<A('.07')
            assert t+dt-T<A('1e-22')
        else:
            mm=flow_m(m,dt,r)
            # log derivative of H*m^5*x at y >= U_T
            h=H+5/(m.max(mm))-5*r/4+8*a*g.min(0)
            assert h>0,(case,t,m,g,r,h)
            assert h>A('.004')
            if not t+dt<A(1200):assert h>A('.010')
            margin=margin.min(h.lower())
            if t<5:early=early.min(h.lower())
            m=mm
        if t<400:arr.append((t,dt,k,r))
        tail=t+dt
    assert gap>A('.031'),gap
    assert found and abs(tail-(7800 if isa else 5200))<A('1e-16')
    R=rho0 if isa else a*((1-a)**2*cap*w**3)**((1-a)/a)-A('.05')
    assert H+5/(m.max(4/R))-5*R/4>A('.012')
    assert R-H-(R-rho0)>A('.031') and R>5/A(4)*(H+R-rho0)
    assert A('.045')<R<A('.11') and (isa or R>rho0)
    pr('environments',case,'interest',float(rmin),float(rmax),'kmin',float(km),'gap',float(gap),'monotonicity',float(margin),'early',float(early),'mend',float(m))
    return arr

def profit_map(th):
    # Enclose chi*exp(-1.8 theta)*x(theta) using both endpoints and
    # an enclosure of any positive/negative variation between them.
    if th<theta0:return A(0)
    z0=th.lower().max(theta0); z1=th.upper().max(theta0)
    l0=ell(z0); l1=ell(z1)
    q0=chi*(-d*z0).exp()*xi*l0.expm1()
    q1=chi*(-d*z1).exp()*xi*l1.expm1()
    l=out(l0,l1)
    thh,_,dl,e=state(l)
    # If extreme width causes dependency blowup the naive enclosure is safe.
    raw=chi*(-d*th).exp()*xi*l.expm1()
    if not e<1 or not dl>0: return raw.max(0)
    gp=chi*xi*(-d*th).exp()*(l.exp()/dl-d*l.expm1())
    if gp>0 or gp<0: return q0.union(q1).max(0)
    return raw.intersection(q0+gp*rng(0,(z1-z0).upper())).max(0)
def shoot(data,v,kind,refine=refinement,verbose=False):
    S=b0**h1
    p=5*v**4
    lowest=A(2);highest=A(0)
    btop=cap**h1
    report=0
    prev=A(0); dateL=prev; dateH=None
    pos=False
    for t,dt,k,r in data:
        assert abs(t-prev)<A('1e-18')
        prev=t+dt
        early=t+dt<T+A('1e-18')
        maxdt=(.001 if t<5 else .007 if t<35 else .022)/refine
        n=max(1,math.ceil(float(dt)/maxdt))
        step=dt/n
        mult=(step*r).exp()
        g0=h1*chi*step
        Kfactor=(d*a*k).exp()
        for j in range(n):
            tt=t+j*step
            vvHi=(p.upper().max(0)*mult.upper()/5).root(4).upper()
            yy=out(S,S.upper()+g0*vvHi)
            assert yy>0
            logb=A('1.25')*yy.log()
            psi=(1-logb.exp()/cap).max(0)
            th=logb+a*k
            force=Kfactor*(rng(tt,tt+step)*H).exp()*psi*profit_map(th)
            pp=p.lower().min(p.lower()*mult.upper())-step*mult.upper()*force.upper()
            vvLo=(pp.lower().max(0)/5).root(4).lower()
            if early:
                lowest=lowest.min(vvLo);highest=highest.max(vvHi)
                if th<theta0: dateL=tt+step
                elif th>theta0 and dateH is None: dateH=tt
                assert chi*vvLo*(-h1*logb).exp()*psi>a*slow
            p=p*mult-step*rng(1,mult.upper())*force
            # Integrate at both endpoints via scalar comparison.
            sl=S.lower(); su=S.upper()
            lw=sl+g0*vvLo*(1-(sl+g0*vvLo)**A('1.25')/cap).max(0)
            hi=su+g0*vvHi*(1-su**A('1.25')/cap).max(0)
            S=out(lw,hi.min(btop))
        bl=S.lower()**A('1.25')
        if abs(t+dt-T)<A('1e-18'):
            assert bl>bT and lowest>vlo and highest<vhi and dateH is not None
            pr('early',case,kind,'v extrema',float(lowest),float(highest),'bT >=',float(bl),'adoption outer',float(dateL),float(dateH))
            pos=True
            if kind=='bracket':return True
        if verbose and t+dt>A(report):
            pr('   ',case,kind,round(float(t+dt),4),float(bl),float(S.upper()**A('1.25')),float(p.lower()),float(p.upper()))
            report+=10
        if p<0:
            pr('lower exit',case,kind,float(t+dt),p.upper())
            return pos and kind=='lo'
        if pos and p>0:
            # Use the upper bound on R'/K for all b>=bl and compute
            # the remaining present marginal return discounted to t+dt.
            maxx=A('2.5')/kmin if isa else A(10000)
            bound=maxx*chi*bl**(-d)*(1-bl/cap).max(0)/A('.031')
            K=(k+H*(t+dt)).exp()
            if p>bound*K*A('1.05'):
                pr('upper exit',case,kind,float(t+dt),float(bl),float(p.lower()),float((bound*K).upper()))
                return pos and kind=='hi'
        if p.lower()<0 and p.upper()>10 and t>50:break
    pr('indeterminate',case,kind,float(t+dt),float(bl),float(p.lower()),float(p.upper()))
    return False
