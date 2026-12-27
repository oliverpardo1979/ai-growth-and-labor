"""A posteriori bound on the profit gain of ANY alternative.
The exact feasible reference follows the saved efficiency spline,
with continuity corrections explained in bounds.pieces().
The interest rate here is the exact static rental rate net of depreciation.
"""
import sys,math
import bounds as b
from bounds import A,rng,out,a,w,xi,cap,H,d,eta,h1,pr,grad,val
mlo=A(25); mhi=A(90)
cut=A(1200); last=A(2200)
mratio=rng(4/mhi,4/mlo)
def deriv(c,t):
    return grad(c,t),6*c[0]*t+2*c[1],6*c[0]
def calculate(t0,t,K,B,Q):
    # Compute log(v/V), epsilon/p and their first two derivatives.
    # The use of exp(-l) in the logistic keeps 1 - b/cap positive.
    k=val(K,t); l=val(B,t); q=val(Q,t)
    dk,ddk,_=deriv(K,t)
    dl,ddl,dddl=deriv(B,t)
    dq,ddq,dddq=deriv(Q,t)
    if not dl>0:return None
    z=(-l).exp()
    bt=cap/(1+z); room=z/(1+z); frac=1/(1+z)
    logb=bt.log()
    dp=-room*frac*dl
    ddp=room*frac*((2*frac-1)*dl**2-ddl)
    Bp=room*dl
    Bpp=dp*dl+room*ddl
    arg=logb+a*k
    el=b.invrange(arg)
    th,lz,dtheta,e=b.state(el)
    if not dtheta>0 or not e<1:return None
    ellp=(Bp+a*dk)/dtheta
    em=(-el).exp()
    W=1/(1+9*((b.beta-1)*(b.xiL+el)).exp())
    Wp=(1-b.beta)*W*(1-W)
    c=b.beta+(a-b.beta)*W
    cp=(a-b.beta)*Wp
    ddth=cp+(em*(2*cp-c)+(1-em)*(1-b.beta)*(1-2*W)*cp)/(1-e)+((em*c+(1-em)*cp)/(1-e))**2
    ellpp=(Bpp+a*ddk-ddth*ellp**2)/dtheta
    kink=False
    if arg<b.theta0:
        ellp=ellpp=A(0)
    elif not arg>b.theta0:
        ellp=ellp.union(A(0));kink=True
    gx=(1-a)*(W*ellp-dk)
    rent=a*((1-a)*(lz-k)).exp()
    rp=rent*gx
    rpp=rent*(gx**2+(1-a)*(Wp*ellp**2+W*ellpp-ddk))
    fac=(-2*logb-q).exp()
    x=xi*el.expm1()
    u=fac*x
    gu=-2*Bp-dq
    up=gu*u+fac*(x+xi)*ellp
    upp=(gu**2-2*Bpp-ddq)*u+fac*(x+xi)*(ellpp+ellp**2+2*gu*ellp)
    j=A('1.2')*room-1
    lp=H*(t0+t)+q+b.chi.log()+eta*logb+room.log()
    p=lp.exp()
    R=H+dq+j*dl-rent+A('.05')+u
    R1=ddq+j*ddl+A('1.2')*dp*dl-rp+up
    R2=dddq+j*dddl+A('1.2')*(ddp*dl+2*dp*ddl)-rpp+upp
    D=h1*logb+dl.log()-b.chi.log()-(lp-A(5).log())/4
    D1=A('.75')*Bp+ddl/dl-(H+dq-frac*dl)/4
    D2=A('.75')*Bpp+dddl/dl-(ddl/dl)**2-(ddq+dp*dl-frac*ddl)/4
    V=(p/5).root(4)
    operating=((t0+t)*H+a*k+(1-a)*lz).exp()*(1-a)*W*(1-em)*e
    return R,R1,R2,D,D1,D2,kink,p,u,V,x,k,bt,rent-A('.05'),operating
def boundcell(t0,L,R,K,B,Q,before,depth=0):
    global maxG,maxD,maxV,integ,loss,maxE,maxDV,maxdepth,ncells,terminal
    global intR,profit,profEnd,progressErr,controlLoss
    mid=(L+R)/2
    rad=((R-L)/2).upper()
    dt=rng(-rad,rad)
    wide=calculate(t0,rng(L,R),K,B,Q)
    if wide is not None:
        ctr=calculate(t0,mid,K,B,Q)
        G1,G2,D2=wide[1],wide[2],wide[5]
        G=(ctr[0]+G1*dt if wide[6] else ctr[0]+(ctr[1]+dt*G2/2)*dt)
        D=ctr[3]+(ctr[4]+dt*D2/2)*dt
        p,u,V,x,k,bt,rate,op=wide[7:]
        v=V*D.exp()
        vd=V*D.expm1()
        dtop=abs(D).upper()
        if before:
            ee=abs(p*G).upper()
            vv=abs(vd).upper()
            ok=(ee<A('1e-6') and vv<A('1e-6') and dtop<A('3e-6')
                and V>b.vlo and V<b.vhi and v>b.vlo and v<b.vhi)
        else:
            err=((-D).exp()*G+(-D).expm1()*(mratio-u))
            ok=(u>0 and abs(err)<A('1e-5')*u and dtop<A('3e-6') and bt>b.bT)
        if ok and V<10 and v<10 and rate>0 and depth>=b.refinement-1:
            if t0+L<cut:
                dr=rate*(R-L)
                profit+=(-(intR+rng(0,dr.upper()))).exp()*(op-v**5)*(R-L)
                intR+=dr
                profEnd=t0+R
                progressErr=(progressErr+abs(vd)*(R-L)).upper()
                # Execute the displayed M from q instead of differentiating B.
                # Linear terms telescope with the same p as in the dual proof.
                lip=8*b.chi*b.bT**(-h1)
                curvature=A(100) if before else lip*u*p*(lip*progressErr).exp()
                inc=progressErr*(abs(p*G)+curvature*progressErr/2)
                controlLoss=(controlLoss+(-(t0+L)*A('.045')).exp()*inc*(R-L)).upper()
            if before:
                maxE=maxE.max(ee);maxDV=maxDV.max(vv)
            else:
                maxG=maxG.max((abs(err)/u).upper())
                upper=((-(t0+L)*A('.045')).exp()*(R-L)).upper()
                integ=(integ+upper*(u*p*v).upper()).upper()
                if not t0+R<last and t0+L<last:
                    ratio=A('2.5')/x if b.isa else A(10000)*k.exp()/x
                    assert ratio*mhi*u/4<(A('.01')*(last-cut)).exp()
                    terminal=True
            maxD=maxD.max(dtop)
            vmax=V.max(v)
            maxV=maxV.max(vmax.upper())
            loss=(loss+((-(t0+L)*A('.045')).exp()*(R-L)*10*vmax**3*vd**2).upper()).upper()
            maxdepth=max(depth,maxdepth)
            ncells+=1
            return
    assert depth<30,(b.case,t0,L,R,wide,G,D)
    boundcell(t0,L,mid,K,B,Q,before,depth+1)
    boundcell(t0,mid,R,K,B,Q,before,depth+1)
def run(key):
    global maxG,maxD,maxV,integ,loss,maxE,maxDV,maxdepth,ncells,terminal
    global intR,profit,profEnd,progressErr,controlLoss
    progressErr=controlLoss=A(0)
    intR=profit=profEnd=A(0)
    b.params(key); b.init_hint()
    maxE=maxD=maxDV=maxG=maxV=integ=loss=A(0)
    maxdepth=ncells=0; terminal=False
    for t0,t1,K,B,C,Q in b.pieces():
        if t0<last:
            if t0<b.T and t1>b.T:
                boundcell(t0,A(0),b.T-t0,K,B,Q,True)
                boundcell(t0,b.T-t0,t1-t0,K,B,Q,False)
            else:
                assert t1<b.T or t0>b.T
                boundcell(t0,A(0),t1-t0,K,B,Q,t1<b.T)
        else:
            z=rng(0,t1-t0)
            dl=grad(B,z)
            assert dl>0 and cap**h1*dl/b.chi<10
            pUpper=(H*(t0+z)+val(Q,z)-val(B,z)).exp()*b.chi*cap**eta
            assert pUpper<5*10**4
    assert terminal and profEnd>cut-A('1e-20')
    # Hold logit growth at the long-run total capital growth rate after the last observation.
    R0=b.rho0 if b.isa else a*((1-a)**2*cap*w**3)**((1-a)/a)-A('.05')
    assert cap**h1*(H+R0-b.rho0)/b.chi<10
    # Early gain incl continuation at T, using a separate coefficient
    # for positive end-point deviations.
    T=b.T
    d0=maxDV
    lam=2*T/b.m0*(b.vhi/b.vlo)**3
    C0=4*(-A('.07')*T).exp()*b.vlo**3
    Q0=b.curv*T*T/4+10*b.vhi**3*T/b.m0
    N=(1-lam)*C0-Q0
    assert N>0
    h0=T.sqrt()*d0
    lin=A(2)/3*T*T.sqrt()*maxE
    # Auxiliary Jensen term for a constant d0 over an additional interval T.
    aux=lam*T*10*(b.vlo+d0)**3*d0**2
    early=Q0*h0*h0+lin*h0+(lin+2*Q0*h0)**2/(4*N)+aux
    eps=maxG
    dt=-(1-eps).log()/A('.004')
    late=2*dt*eps*(A('.31')*dt).exp()*integ
    Fcut=5*(-A('.045')*cut).exp()*(mhi*10/mlo)**4*cut*10
    assert (1/A('4.5')+xi/A('4.5')+10000)**(1-a)<1000
    tail=1000*6*(-A('.031')*cut).exp()/A('.031')+10**5*(-A('.045')*cut).exp()/A('.045')
    total=early+late+loss+Fcut+tail
    lower=(profit-tail).lower()
    pr(key,'cells',ncells,'max depth',maxdepth,'errors',*(float(j) for j in [maxE,maxDV,maxD,maxG,maxV,integ]))
    pr(key,'gap: early, band, convexity, boundary, tail',*(float(j) for j in [early,late,loss,Fcut,tail]))
    pr(key,'GAIN UPPER BOUND',total.upper())
    pr(key,'profit floor, relative gain ceiling',lower,(total/lower).upper())
    assert lower>0 and total/lower<A('1e-7')
    transfer=controlLoss+(-A('.045')*cut).exp()*5*10**4*progressErr+tail
    rel=(total+transfer)/(lower-transfer)
    pr(key,'transfer, full gap, full relative gap',transfer.upper(),(total+transfer).upper(),rel.upper())
    limits=dict(A1='2.4e-9',A2='2.2e-9',B1='3.8e-9',B2='2.4e-8')
    assert lower>transfer and rel<A(limits[key])
    assert total<A('1e-6')
if __name__=='__main__':
    for key in (sys.argv[1:] or b.cases):run(key)
