"""Two fixed groups, mobile capital, one AI monopoly, perfect substitutes.
Parameters from Table 2 with its underlying precision, labor weights 1/2.
Use figure.py to solve the two-activity benchmark and reproduce Figure 10."""
from pathlib import Path
import numpy as np
from scipy.special import expit
from scipy.integrate import solve_bvp
from scipy.optimize import brentq
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.optimize import minimize_scalar
dir0=Path(__file__).resolve().parent
a=.33; n=.003; gam=.01; d=.05; rho=.04; eta=.20; h=n+gam
sC=.9; sS=1.5; om=.1; xi=.1
v0=(1-a)*(a/(rho+gam+d))**(a/(1-a))
Bmax=1.10/(v0*(1-a)*om**3)
xiS=.1
def shift(s):return xiS if s==sS else xi
def tech(u,s):
    return (1-om+om*(u+shift(s))**(1-1/s))**(s/(s-1))
def mu0(s):
    return om*(tech(0,s)/shift(s))**(1/s)
B0=.5/(v0*mu0(sC))
L0=np.log(B0/(Bmax-B0))
def static(t,branch=1,ell=.5):
    # t=log(1+x_j/xi) with j=C on the lower branch, S on the other
    f=sC if branch==0 else sS
    zf=tech(shift(f)*np.expm1(t),f)
    mu=om*(zf/(shift(f)*np.exp(t)))**(1/f)
    def sector(s):
        xi=shift(s)
        if s==f:
            z=zf; x=xi*np.expm1(t)
        elif branch==0:
            z=tech(0.,s)+0.*t; x=0.*t
        else:
            u=(om/mu)**s
            z=((1-om)/(1-u*mu))**(s/(s-1))
            x=z*u-xi
        wage=(1-om)*z**(1/s)+xi*mu if (s==f or branch==1) else z
        elasticity=(x+xi)*s/(1-om)*z**(1-1/s) if (s==f or branch==1) else 0.*t
        return x,z,wage,elasticity
    c,zc,wc,ec=sector(sC)
    b,zs,ws,es=sector(sS)
    x=ell*c+(1-ell)*b; z=ell*zc+(1-ell)*zs
    e=a*mu*x/z+x/(ell*ec+(1-ell)*es)
    price=(1-a)*mu*z**(-a)
    arg=-np.log(price*(1-e))
    return dict(mu=mu,x=x,z=z,xc=c,xs=b,wc=wc,ws=ws,e=e,p=price,D=arg)
def set_shift(value):
    global xiS,top
    xiS=value
    top=brentq(lambda l:static(l,0)['mu']-mu0(sS),0,2)
set_shift(.10)
class Experiment:
    def __init__(self,chi,ell=.5,nt=42001):
        self.ell=ell;self.chi=chi
        self.inv=[]
        for j in [0,1]:
            t=np.linspace(0,np.sqrt(140. if j else top),nt)**2
            f=static(t,j,ell)
            assert np.all(np.diff(f['D'])>0)
            self.inv.append(PchipInterpolator(f['D'],t))
        self.ad=self.inv[0].x[0]
        def excess(D):
            def gain(j):
                raw=static(self.inv[j](D),j,ell)
                return (raw['p']-np.exp(-D))*raw['x']
            return gain(1)-gain(0)
        self.switch=brentq(excess,self.inv[1].x[0],self.inv[0].x[-1],xtol=1.e-14)
        self.parity=static(np.log(1/xiS),1,ell)['D'] # mu=omega_X
        self.z0=ell*tech(0.,sC)+(1-ell)*tech(0.,sS)
        self.k0=self.z0*(a/(rho+gam+d))**(1/(1-a))
        yk=((1-a)**2*Bmax*om**3)**((1-a)/a)
        r=a*yk-d
        self.co=yk*(1-(1-a)**2)-(d+h+r-rho-gam)
        self.qo=(1-a)**2*yk/(r*Bmax)
    def branch(self,D,j):
        val=self.inv[j]
        return static(val(np.clip(D,val.x[0],val.x[-1])),j,self.ell)
    def motion(self,t,F,j,report=False):
        u,l,c,p=F
        k=np.exp(u); b=Bmax*expit(l); room=expit(-l)
        D=np.log(b)+a*u
        stats=self.branch(D if j>=0 else D*0+self.ad-.01,max(0,j))
        x=stats['x']; z=stats['z']
        y=k**a*z**(1-a)
        r=a*y/k-d
        lm=(p+np.log(self.chi*eta)+eta*np.log(b)+np.log(room)+eta*h*t)/(1-eta)
        dl=self.chi*np.exp(eta*(np.log(b)+lm+h*t))/b
        du=(y-np.exp(c)-x/b-np.exp(lm))/k-d-h
        dc=r-(rho+gam)
        dp=r-h-x/b**2*np.exp(-p)-dl*(eta*room-b/Bmax)
        if not report:return np.array([du,dl,dc,dp])
        Q=(1-a)*(k/z)**a
        C=Q*stats['wc']; S=Q*stats['ws']
        return dict(**stats,t=t,K=k,B=b,Y=y,interest=r,growthK=du,Research=np.exp(lm),price=Q*stats['mu'],
          C=C,S=S,rel=S/C,cmpC=C/(v0*tech(0.,sC)),cmpS=S/(v0*tech(0.,sS)),
          dD=room*dl+a*du,delta=D,cons=np.exp(c),shadow=np.exp(p))
    def solve(self,T=1500,tol=1.e-6,guess=None):
        def D(y):
            return np.log(Bmax*expit(y[1]))+a*y[0]
        def bc(U,V,ab):
            u=U[:4];v=V[-4:]
            return np.r_[u[0]-np.log(self.k0),u[1]-L0,V[:8]-U[4:],
                    D(V[:4])-self.ad,D(V[4:8])-self.switch,
                    v[2]-v[0]-np.log(self.co),v[3]-v[0]-np.log(self.qo)]
        def map_time(x,ab,i):
            A,B=np.cumsum(np.exp(ab))
            if i==0:return A*x,A
            if i==1:return A+(B-A)*x,B-A
            log=np.log1p(T-B)
            return B+np.expm1(x*log),np.exp(x*log)*log
        def flow(x,y,ab):
            f=[]
            for i in range(3):
                t,rate=map_time(x,ab,i)
                f.append(self.motion(t,y[4*i:4*i+4],i-1)*rate)
            return np.vstack(f)
        if guess is None: raise ValueError("Supply the collocation starting values.")
        ab,seed=guess
        x=np.linspace(0,1,380)
        Y=np.vstack([seed(map_time(x,ab,i)[0]) for i in range(3)])
        with np.errstate(over='ignore',invalid='ignore', divide='ignore'):
            ans=solve_bvp(flow,bc,x,Y,p=ab,tol=tol,max_nodes=16000,verbose=0)
        if not ans.success:raise ValueError((ans.message,ans.p,np.max(ans.rms_residuals)))
        self.resid=np.max(ans.rms_residuals)
        self.bc=np.max(np.abs(bc(ans.y[:,0],ans.y[:,-1],ans.p)))
        self.sol=ans.sol;self.T=T;self.ab=ans.p; self.A,self.B=np.cumsum(np.exp(ans.p))
        self.E=brentq(lambda t:D(self.at(t))-self.parity,self.B,300.)
        return self
    def at(self,t):
        t=np.asarray(t)
        y=np.clip(t-self.B,0,None)
        u=np.minimum(t/self.A,1.)
        r=np.clip((t-self.A)/(self.B-self.A),0,1)
        v=np.log1p(y)/np.log1p(self.T-self.B)
        return np.where(t<self.A,self.sol(u)[:4],np.where(t<self.B,self.sol(r)[4:8],self.sol(v)[8:]))
    def path(self,t):
        t=np.asarray(t); F=self.at(t)
        paths=[self.motion(t,F,i,True) for i in [-1,0,1]]
        return {k:np.where(t<self.A,paths[0][k],np.where(t<self.B,paths[1][k],paths[2][k])) for k in paths[0]}
def rootdate(p):
    return brentq(lambda t:p.path(t)['cmpC']-p.path(t)['cmpS'],p.E,300)
def guess_from(seed):
    return seed['ab'],CubicSpline(seed['ts'],seed['Y'],axis=1)
def check(chi=7.5,ell=.5):
    seedfile=dir0/'inicio75_50.npz'
    with np.load(seedfile,allow_pickle=False) as f:
        guess=guess_from(f)
    sol1=Experiment(chi,ell,nt=42001).solve(2350,1e-7,guess)
    sol2=Experiment(chi,ell,nt=90001).solve(3300,2e-9,guess)
    aa=lambda p:np.array([p.A,p.B,p.E,rootdate(p)])
    print('chi,ell',chi,ell,'A,B,E,catch',aa(sol2),'max dt',abs(aa(sol2)-aa(sol1)).max(),'ode,bc',sol2.resid,sol2.bc)
    t=np.unique(np.r_[np.arange(0.,200,.025),np.linspace(200.,2300.,1600),sol2.E])
    assert np.max(np.abs(aa(sol2)-aa(sol1)))<1.e-5
    R=sol2.path(t)
    print('min dD, max dev, st',min(R['dD']),max(abs(sol1.at(t).flatten()-sol2.at(t).flatten())),R['rel'][0])
    assert np.all(R['dD']>0.)
    if xiS==.1:assert np.min(R['rel'])>=1-1e-10
    # Cross-check the maximum on both branches at the switch,
    # around it and throughout the time interval.
    tst=np.r_[np.linspace(sol2.ad+.001,sol2.switch-.001,12),sol2.switch-1.e-5,
              sol2.switch+1.e-5,np.linspace(sol2.switch+.001,sol2.inv[0].x[-1],12),np.linspace(2.1,36,10)]
    errors=[]
    for D in tst:
        def prof(l,j):
            u=static(l,j,ell)
            return u['x']*(u['p']-np.exp(-D))
        opt=[]
        for j in [0,1]:
            opt.append(-minimize_scalar(lambda ellx:-prof(ellx,j),bounds=(0,top if j==0 else 140),method='bounded',options={'xatol':1e-12}).fun)
        v=sol2.branch(D,int(D>sol2.switch))
        ref=v['x']*(v['p']-np.exp(-D))
        errors.append(abs(max(opt)-ref)/max(abs(ref),1.e-4))
    print('static opt. rel. error',max(errors))
    assert max(errors)<2e-9
    return sol2
