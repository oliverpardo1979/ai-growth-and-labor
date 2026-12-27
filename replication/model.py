"""Technology, competitive benchmark, monopoly choices and transition equations.
Positive-shift specification of Sections 2–5. All times are in years.
Inputs s, b, chi and bound denote sigma_inf, initial efficiency, research
productivity and the upper bound. The solution uses log capital, the logit
of efficiency relative to the bound, log consumption and log shadow value.
Capital, consumption and the shadow value are divided by effective labor.
"""
import math
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
from scipy.special import expit

a=.33; w=.10; xi=.10
n=.003; gamma=.01; h=n+gamma; rho=.04; delta=.05; eta=.20
r0=rho+gamma; rental=r0+delta; lam=rho-n
v=(1-a)*(a/rental)**(a/(1-a))
cap=1.10/(v*(1-a)*w**3)
Bstd=cap/100


def tech(x,s):
    """y = k^a z^(1-a). P=(1-a)(k/z)^a z'. e=-d ln P/d ln x."""
    y=x+xi
    beta=1/s
    t=w*y**(1-beta)
    z=(1-w+t)**(1/(1-beta)) if s!=1 else y**w
    W=t/(1-w+t)
    l=x/y
    share=l*W
    e=l*(beta+(a-beta)*W)
    zp=z*W/y
    de=(1-l)*e+l*l*(a-beta)*(1-beta)*W*(1-W)
    return z,zp,share,e,de

def sigma(x,s):
    with np.errstate(divide='ignore'):
        return s*(1+xi/np.asarray(x))*(1+w/(1-w)*xi/(x+xi)**(1/s))

def price(x,k,s):
    z,zp,sh,e,de=tech(x,s)
    return (1-a)*(k/z)**a*zp

def sales_at(k,b,s):
    """Independent static solution by bracketing."""
    def f(x):
        return price(x,k,s)*b*(1-tech(x,s)[3])-1
    if f(0)<=0: return 0.
    hi=1.
    while f(hi)>0: hi*=4
    return brentq(f,0.,hi,xtol=1e-15,rtol=1.5e-15)

def bad(s):
    return 1/(v*tech(0.,s)[1])

def baseline(s,b):
    x=brentq(lambda j:v*tech(j,s)[1]-1/b,0.,1.e13,xtol=1e-14) if b>bad(s) else 0.
    z,_,sx,_,_=tech(x,s)
    k=z*(a/rental)**(1/(1-a))
    y=k**a*z**(1-a)
    return dict(k=k,c=y-x/b-(delta+h)*k,y=y,x=x,w=(1-a)*(1-sx)*y,
                r=r0,ls=(1-a)*(1-sx),i=(delta+h)*k,unit_cost=1/b,
                b=b,sig=float(sigma(x,s)))

def terminal(s,cap):
    if s<=1 or v*(1-a)*cap*w**(s/(s-1)) < 1:
        x=brentq(lambda t:v*tech(t,s)[1]*(1-tech(t,s)[3])*cap-1,0.,1e30,xtol=1e-14,maxiter=400)
        z,_,sx,_,_=tech(x,s)
        k=z*(a/rental)**(1/(1-a))
        R=r0; dk=0.; j=x/k
    else:
        R=a*((1-a)**2*cap*w**(s/(s-1)))**((1-a)/a)-delta
        dk=R-r0
        assert dk>0
        k=x=math.inf; sx=1.
        j=(1-a)**2*cap*(R+delta)/a
    yk=(R+delta)/a
    ck=yk-j/cap-(delta+h+dk)
    return dict(r=R,dk=dk,k=k,x=x,yk=yk,ck=ck,qk=j/(R*cap**2),j=j,ls=(1-a)*(1-sx))

class Model:
    def __init__(self,s,b,chi,bound=cap,nt=30001):
        self.cap=bound
        self.s=s; self.b=b; self.chi=chi
        self.ref=baseline(s,b); self.end=terminal(s,bound)
        self.l0=math.log(b/(bound-b))
        if s<1 and 1-tech(100.,s)[3]<0:
            self.xr=brentq(lambda j:1-tech(j,s)[3],.01,100.)
            xs=np.r_[0.,self.xr*expit(np.linspace(-16,17,nt))]
        elif s<1:
            xs=np.r_[0.,np.exp(np.linspace(-17,np.log(100.),nt))]
        else:
            xs=np.r_[0.,np.exp(np.linspace(-17,180,nt))]
        z,zp,sh,e,de=tech(xs,s)
        theta=-np.log((1-a)*zp*(1-e)*z**(-a))
        self.lo,self.hi=theta[0],theta[-1]
        self.inverse=PchipInterpolator(theta,np.log1p(xs/xi))

    def stat(self,u,b):
        """At u=log(k), evaluate the exact zero-sales corner, otherwise invert MR."""
        arg=np.log(b)+a*u
        x=xi*np.expm1(self.inverse(np.clip(arg,self.lo,self.hi)))
        z,zp,sh,e,de=tech(x,self.s)
        # one Newton correction in log x, stable also for vanishing sales
        mr=(1-a)*zp*(1-e)*np.exp(arg-a*np.log(z))
        J=e+de/(1-e)
        x=x*np.exp(np.where(arg>self.lo,np.log(mr)/np.maximum(J,1e-22),0.))
        z,zp,sh,e,de=tech(x,self.s)
        y=np.exp(a*u)*z**(1-a)
        r=a*y/np.exp(u)-delta
        return x,y,r,sh,e,(1-a)*y*zp/z

    def dyn(self,t,F,values=False):
        # log(K/H), logit(B/Bbar), log(C/H), log(q/H)
        cap=self.cap
        u,l,c,p=F
        b=cap*expit(l)
        room=expit(-l)
        x,y,r,sh,e,pr=self.stat(u,b)
        lm=(p+np.log(self.chi*eta)+eta*np.log(b)+np.log(room)+eta*h*t)/(1-eta)
        m=np.exp(lm)  # M/H
        dl=self.chi*np.exp(eta*(np.log(b)+lm+h*t))/b
        du=(y-np.exp(c)-x/b-m)/np.exp(u)-delta-h
        dc=r-r0
        dp=r-h-x/b**2*np.exp(-p)-dl*(eta*room-b/cap)
        if values:
            # Compute 1 - sh directly even when x is very large.
            share_l = (1-a)*((1-w)+w*xi*(x+xi)**(-1/self.s))/((1-w)+w*(x+xi)**(1-1/self.s))
            return dict(b=b,x=x,y=y,r=r,w=share_l*y,c=np.exp(c),k=np.exp(u),m=m,
                        q=np.exp(p),ls=share_l,p=pr,e=e,sh=sh,dl=dl,du=du,
                        net=(pr-1/b)*x-m,inv=y-np.exp(c)-m-x/b,room=room)
        return np.array([du,dl,dc,dp])

    def bc(self,initial,final):
        e=self.end
        kt=final[0] if e['dk']>0 else np.log(e['k'])
        return np.array([initial[0]-np.log(self.ref['k']),initial[1]-self.l0,
                         final[2]-kt-np.log(e['ck']),final[3]-kt-np.log(e['qk'])])
