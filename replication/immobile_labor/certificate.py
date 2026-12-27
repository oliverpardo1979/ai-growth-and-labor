"""Interval verification for the two-activity example. Run without -O.
All non-integer inputs to Arb use decimal strings. Floats are only used
to locate candidate bins, for printing, or to choose bisection midpoints.
Every bracket and every pass/fail decision is checked using Arb.
"""
from pathlib import Path
from bisect import bisect_left
import sys
from flint import arb as A, ctx
ctx.prec=96
if not __debug__: raise RuntimeError("Run without -O")
a=A(".33")
xi=A(".1")
s1=A(".9")
s2=A("1.5")
w=A(".9")
om=A(".1")
Hrate=A(".013")
v0=(1-a)*(a/A(".1"))**(a/(1-a))
cap=A("1.1")/(v0*(1-a)*om**3)
zS0=(w+om*xi.root(3))**3
zC0=1/(w+om/xi.root(9))**9
b0=A(".5")/(v0*om*(zC0/xi)**(1/s1))
assert A("1360.99")<cap<A("1361")
def span(l,r):
    return A(l).union(A(r))
def static(l,j,tail=False):
    # l=log(1+x_j/xi) on branch j. On the tail w0=exp(-l/3).
    if j==0:
        r=xi*l.exp()
        z1=1/(w+om*r**(-1/A(9)))**9
        mu=om*(z1/r)**(1/s1)
        G=w*z1**(1/A(9))/s1
        dG=G*(1-s1)*(1-s1*G)/s1
        X=(r-xi)/2
        Z=(z1+zS0)/2
        E=dE=r/2
    else:
        # X, Z, E=dx/dl and dE are scaled by exp(-l).
        v=l if tail else (-l/3).exp()
        u=v**3
        q=w*v+om*xi.root(3)
        mu=om*q**2/xi.root(3)**2
        G=w*v/(s2*q)
        dG=G*(1-s2)*(1-s2*G)/s2
        # y_1=x_C+xi and a_1 = the unshifted CES share
        a1=om**s1*mu**(1-s1)
        z1=((1-a1)/w)**9
        y1=z1*(om/mu)**s1
        e1=G*s1*y1/(1-a1)
        de1=e1*((1-s2)*(1-s2*G)/s2+G*(s1+(s1-1)*a1)/(1-a1))
        X=(xi+u*(y1-2*xi))/2
        Z=(q**3+u*z1)/2
        E=(xi+u*e1)/2
        dE=(xi+u*de1)/2
    e=G*X/E+a*mu*X/Z
    de=G*(1-X*dE/E**2)+dG*X/E+a*mu/Z*(E*(1-mu*X/Z)-G*X)
    dtheta=G+a*mu*E/Z+de/(1-e)
    if tail:return e,dtheta
    logp=((1-a)*mu).log()-a*(Z.log()+(l if j else 0))
    theta=-logp-(1-e).log()
    if j:
        X=X*l.exp()
        E=E*l.exp()
    return theta,X,logp.exp(),E,dtheta,e,mu
def inv(z,j):
    l=A(0)
    r=A(1 if j==0 else 5)
    assert static(l,j)[0]<z<static(r,j)[0]
    for _ in range(66):
        x=(l+r)/2
        if static(x,j)[0]<z:l=x
        else:
            assert static(x,j)[0]>z
            r=x
    return span(l,r)
def gain(z):
    def val(j):
        _,x,price,*_=static(inv(z,j),j)
        return (price-(-z).exp())*x
    return val(1)-val(0)
aL=A(".86570511322");aH=A(".86570511324")
muS=om*(zS0/xi)**(1/s2)
assert static(aL,0)[-1]>muS>static(aH,0)[-1]
lo=A("1.838136464030");hi=A("1.838136464033")
assert gain(lo)<0<gain(hi)
assert static(aL,0)[0]>hi and static(A(0),1)[0]<lo
switch=span(lo,hi)
ad=static(A(0),0)[0]
def gridproof():
    # At the join, count the entire positive jump plus a
    # slight overlap in both continuous branches.
    factor=A("7.5")*A("4.9")**(a*A("1.8"))
    cut0=A(".738971")
    cut1=A(".141259")
    assert static(cut0,0)[0]>hi and static(cut1,1)[0]<lo
    variation=factor*(-A("1.8")*switch).exp()*(static(inv(hi,1),1)[1]-static(inv(lo,0),0)[1])
    # Scaled marginal sales, before applying 1-b/cap.
    peak=A(0)
    for j,start,end in [(0,A(0),A(".866")),(1,A(0),A(21))]:
        n=1000 if not j else 21000
        step=(end-start)/n
        for i in range(n):
            l=span(start+i*step,start+(i+1)*step)
            z,X,price,E,dz,e,mu=static(l,j)
            assert dz>0 and e<1,(i,j)
            if (j==0 and l>cut0) or (j==1 and l<cut1):continue
            g=factor*(-A("1.8")*z).exp()
            if not z>(cap*A('4.9')**a).log():peak=peak.max(g*X)
            if not z>A("4.2"):
                variation+=step*g*(E-A("1.8")*X*dz).max(0)
    e,dz=static(span(0,A(".001")),1,True)
    assert dz>0 and e<1 and (-A(7)).exp()<A(".001")
    assert static(A(21),1)[0]>(cap*A("4.9")**a).log()
    print("Static, max and positive variation",peak.upper(),variation.upper(),flush=True)
    assert peak<A(".075") and variation<A(".093")

# Enclose M(z)=7.5 exp(-1.8 z)x(z) on all argument bins touched by a step.
# Only the cutoff of the maximizing branch changes discontinuously.
def make_map(N=2000):
    data=[]
    start=A("-3")
    def append(z,M):
        data.append((z,M))
    append(start,A(0))
    for j in [0,1]:
        l0=A(0) if j==0 else inv(hi,1)
        l1=inv(lo,0) if j==0 else A(26)
        n=int(float(l1-l0)*N)+1
        step=(l1-l0)/n
        for i in range(n):
            m=l0+i*step
            z,x,pr,ed,zt,*_=static(m+step/2,j)
            arg,_,_,_,_,_,_=static(m,j)
            full,X,_,E,dz,*_=static(span(m,m+step),j)
            slope=A("7.5")*(-A("1.8")*full).exp()*(E-A("1.8")*X*dz)
            g=A("7.5")*(-A("1.8")*z).exp()*x+slope*span(-step/2,step/2)
            append(arg,g.max(0))
        if j==0:
            a0=static(span(inv(lo,0),inv(hi,0)),0)[1]
            a1=static(span(inv(lo,1),inv(hi,1)),1)[1]
            append(lo,A("7.5")*(-A("1.8")*switch).exp()*span(a0,a1))
    last=static(A(26),1)[0]
    assert last>A("9.8")
    # A range tree with outward bounds.
    keys=[z for z,m in data]+[last]
    assert all(a<b for a,b in zip(keys,keys[1:]))
    fastkeys=list(map(float,keys))
    rows=[[m for z,m in data]]
    # Keep ranges of endpoints via min/max and avoid compounding rounding.
    L=len(data)
    while len(rows[-1])>1:
        w=rows[-1]
        rows.append([v.union(u) for v,u in zip(w[::2],w[1::2])]+([w[-1]] if len(w)%2 else []))
    def query(I):
        j=bisect_left(fastkeys,float(I.lower()))-2
        m=bisect_left(fastkeys,float(I.upper()))+1
        while j+1<L and keys[j+1]<I: j+=1
        while m>0 and keys[m-1]>I:m-=1
        assert 0<=j<m<=L and keys[j]<I<keys[m],(j,m,L,I)
        s=None
        for row in rows:
            if j%2:
                s=row[j] if s is None else s.union(row[j])
                j+=1
            if m%2:
                m-=1
                s=row[m] if s is None else s.union(row[m])
            if j==m:break
            j//=2
            m//=2
        return s.max(0)
    print("Marginal profit table ready",L,flush=True)
    return query

def inputs():
    import csv
    data=[]
    with Path(__file__).with_name('environment.csv').open(encoding='utf-8') as f:
        for t,k,r in list(csv.reader(f))[1:]:
            data.append((A(t),A(k),A(r)))
    assert len(data)==3177
    m=A(30)
    gap=A(".1")
    path=[]
    for i,((t0,k0,r0),(t1,k1,r1)) in enumerate(zip(data,data[1:])):
        early=i<220
        dt=A(".01" if early else ".05")
        assert abs(t0-(A(i)/100 if early else A("2.2")+A(i-220)/20))<A("1e-20")
        assert abs(t1-t0-dt)<A("1e-20")
        k=span(k0,k1)+span("-0.00001","0.00001")
        r=span(r0,r1)+span("-0.000005","0.000005")
        if early:
            assert abs(k1-k0)/dt<A(".03") and A("4.6")<k.exp()<A("4.9")
            if i==76:r=span(".053",".056")
            assert A(".02")<r<A(".07")
        else:
            assert k1>k0 and A(".05")<r<A(".1")
            m,g=advance_m(dt,r,m)
            gap=gap.min(g)
        path.append((t0,dt,k,r))
    assert abs(data[-1][0]-150)<A('1e-18') and 1701<data[-1][1].exp()<1799
    for dur,rl,ru in [(30,'.090','.096'),(20,'.087','.092'),(20,'.084','.088'),(30,'.080','.085'),(50,'.077','.081'),(100,'.070','.079')]:
        for _ in range(dur):
            m,g=advance_m(A(1),span(rl,ru),m)
            gap=gap.min(g)
    assert m<4/A('.070')
    assert A('.070')*5/4+Hrate>A('.079')*5/4
    print("Weight check",gap.lower(),m,flush=True)
    return path
def advance_m(dt,r,m):
    # m'=1-rm/4. The comparison equation uses the lower interest rate.
    L=r.lower()
    upper=4/L+(m-4/L)*(-dt*L/4).exp()
    gap=5/(m.max(upper))+Hrate-r*5/4
    assert gap>0,(m,upper,r,gap)
    return upper.upper(),gap
def shoot(query,path,v,short=False,detail=False):
    S=b0**A(".8")
    p=5*v**4
    vmax=A(0)
    vmin=A(2)
    witness={}
    for i,(t,dt,k,r) in enumerate(path):
        if short and i>=456:break
        count=10 if i<220 else 5
        step=dt/count
        mult=(step*r).exp()
        Hk=(A("1.8")*a*k+span(t,t+dt)*Hrate).exp()
        for _ in range(count):
            # On the step p(t)<=max(p_i,0) exp(r_max dt).
            vhi=(p.upper().max(0)*mult.upper()/5).root(4).upper()
            X=span(S.lower(),S.upper()+6*step*vhi)
            assert X>0
            logb=A("1.25")*X.log()
            psi=(1-logb.exp()/cap).max(0)
            force=Hk*psi*query(logb+a*k)
            # p'=rp-force, by variation of constants. Extend by v=0 when p<0.
            plo=(p.lower().min(p.lower()*mult.upper())-step*mult.upper()*force.upper()).lower()
            vlo=(plo.max(0)/5).root(4).lower()
            if i<220:
                vmin=vmin.min(vlo)
                vmax=vmax.max(vhi)
            p=p*mult-step*span(1,mult.upper())*force
            # Scalar comparison starting at either endpoint for S=b^.8.
            def move(y,vin,lower):
                if lower:y1=y+6*step*vin
                else:y1=y
                return y+6*step*vin*(1-y1**A("1.25")/cap).max(0)
            S=span(move(S.lower(),vlo,True),move(S.upper(),vhi,False))
        if short and i in (219,255,271,275,295,375,447,453,455):
            witness[i]=(A("1.25")*S.log()+a*k)
            assert abs(t+dt-(A('2.2')+A(i-219)/20))<A("1e-20")
        if not short and i>=220 and i<350:
            assert S.lower()**A("1.25")>11
        if p<0:break
    print("shot",v,"early speed",vmin.lower(),vmax.upper(),flush=True)
    if short:
        assert len(witness)==9
        cross,catch=roots()
        assert witness[219]>hi and witness[271]<cross<witness[275]  # at 4.8 and 5.0
        assert witness[375]<catch and witness[447]<catch<witness[453]  # 10.0, 13.6, 13.9
        assert witness[255]<A("3.70") and witness[275]<A("3.96")
        assert wages(inv_large(A("3.70")))>wages(inv_large(A("3.96")))
        print("Certified wage reversals, effective demand index:")
        print({str(A(i-175)/20):str(q) for i,q in witness.items()})
    else:
        print("end",float(t+dt),"B lower, p lower and upper", (S**A("1.25")).lower(),p.lower(),p.upper(),flush=True)
    return vmin,vmax,p,S**A('1.25'),i
def inv_large(z):return inv(z,1)
def wages(l):
    th,X,price,E,dz,e,mu=static(l,1)
    def g(s):
        return w*(w/(1-om**s*mu**(1-s)))**(1/(s-1))+xi*mu
    return g(s2)/g(s1)
def roots():
    L=A(3);R=A(6)
    for _ in range(57):
        l=(L+R)/2
        ratio=wages(l)
        if ratio>zS0/zC0:R=l
        else:
            assert ratio<zS0/zC0
            L=l
    return static(A(10).log(),1)[0],static(span(L,R),1)[0]

def constants():
    # Large and small control changes, terminal term and weights.
    T=A('2.2')
    assert (-A('.07')*T).exp()>A('.85')
    assert A('.85')*4*A('.48')**3>A('.376')
    assert A('.075')*2*T**A('1.5')/3<A('.164')
    assert A('.093')*T/(2*A('.45'))<A('.228')
    assert 10*A('.55')**3*T/30<A('.123')
    assert T/30*(A('.55')/A('.48'))**3<A('.12')
    assert A('.228')+A('.123')<A('.376')
    assert A('.228')<(1-A('.12'))*A('.376')
    b=A(37)
    assert (b**A('.8')-b0**A('.8'))/6>A('.55')*T+T.sqrt()
    assert (b*A('4.9')**a).log()<A('4.2')
    high=A('4.2').exp()/A('4.6')**a
    assert high**A('.8')/(A('7.5')*(1-high/cap))*a*A('.03')<A('.03')
    assert A('.48')*T>(A(10)**A('.8')-b0**A('.8'))/(6*(1-10/cap))
    # An optimizer's sales are bounded by 2000 k on the remote tail.
    _,x,_,_,_,_,mu=static(A(17),1)
    assert x<2000*1700 and mu<A(".0013")
    assert cap*(1-a)*A(".0013")*(A(".5")**a)<1
    cost=2000*A('7.5')*cap**A('.2')*(1-1343/cap)/1343**2
    assert cost/A('.005')<A('.1')<1600/(1800*(150*Hrate).exp())
    # All candidate speeds in the shooting bracket cross the join transversally.
    assert (A(14)**A('.8')-b0**A('.8'))/6>A('.55')*T
    assert A('.48')*A('7.5')*A(14)**(-A('.8'))*(1-14/cap)>a*A('.03')
    assert 10*A("4.6")**a>hi.exp()
    print("Analytic inequalities OK")
if __name__=="__main__":
    constants()
    gridproof()
    path=inputs()
    query=make_map()
    for level in [A(".518"),A(".5205"),span(".518",".5205")]:
        test=not(level<A(".519") or level>A(".5195"))
        vmin,vmax,p,b,i=shoot(query,path,level,test)
        assert vmin>A('.48') and vmax<A('.55')
        if test:assert i==456
        elif level<A('.519'):assert p<0
        else:assert b>1343 and p>1600 and i==3175
    print("All enclosures passed.")
