# Bounding the value of a change in the simulated research plan

This note documents `gap.py`. It uses the notation and comparison argument of Lemma S3. S4.2 constructs the exact optimizer for each given environment. This calculation separately bounds how much the developer could gain by departing from the simulated control. It does not infer a bound on the entire path from the bracket for the initial speed.

## Two feasible ways to reconstruct expenditure

Write $\widehat b$ for the continuous efficiency path from the archived coefficients, $\widehat U=u(\widehat b)$ and $\widehat v=\dot{\widehat U}$. Spending $\widehat v^5$ would generate that efficiency path exactly. Alternatively, the first-order condition used in the simulation gives spending $\widehat V^5$, where $\widehat p=q f(\widehat b)$ and $\widehat V=(\widehat p/5)^{1/4}$. When executing this second control, integrate its speed from zero to recover progress. In both comparisons sales are optimized at the efficiency actually attained.

Let $\ell=\log[\widehat b/(\overline B-\widehat b)]$, $Q=\log(q/H)$ and $\psi=1-\widehat b/\overline B$. With $\varepsilon=\dot{\widehat p}-r\widehat p+R'_t(\widehat U_t)$, the identities used in `calculate` are

$$
\widehat v=\widehat b^{0.8}\dot\ell/\chi,\qquad
\frac{\varepsilon}{\widehat p}=h+\dot Q+(1.2\psi-1)\dot\ell-r+
\frac{x^*}{\widehat b^2\exp Q}.
$$

Here $h=0.013$ and the rate $r$ is the net rental rate at the archived efficiency. The program encloses this residual and $\log(\widehat v/\widehat V)$ by Taylor expansion on each cell, using one-sided derivative bounds for the residual at adoption. All derivative bounds are essential bounds. Put $S=1200$ and $R=2200$ years. Through $R$ both speeds are positive and below 10, with $|\log(\widehat v/\widehat V)|<3\cdot10^{-6}$. From there to the last knot the program checks the speed bounds directly. Beyond the archive either reference can use any speed between zero and 10. Deviating plans have no such restriction.

## Initial deviations

Write $\mathcal C(v,d)=(v+d)^5-v^5-5v^4d$. Use the proof of S3 with $L(\widehat U_t)=m_t\widehat V_t$ between $T$ and $R$. Below $\widehat U_T$ use slope one and above $\widehat U_R$ use a constant. The next section verifies $L'\le1$. For an alternative speed $v$ put

$$
E=\|v-\widehat V\|_{L^2[0,T]},\quad
d_0=\sup_{[0,T]}|\widehat v-\widehat V|,\quad
z_0=\sqrt T d_0,\quad
a_0=\tfrac23 T^{3/2}\sup_{[0,T]}|\varepsilon|.
$$

Then $|u_t-\widehat U_t|\le\sqrt t(E+z_0)$ through $T$. Integration by parts adds at most $a_0(E+z_0)$. The cost of using $\widehat v$ instead of $\widehat V$ in the pointwise comparison, throughout $[0,S]$, is at most

$$
P_0=\int_0^S e^{-0.045t}10\max(\widehat V,\widehat v)^3(\widehat v-\widehat V)^2\,dt .
$$

Use the speed bounds and $C_R$ from S4.2, which also hold for the two reference speeds through $T$. Define

$$
C_0=4e^{-0.07T}\underline V^3,\quad
\lambda_+=\frac{2T}{m_T}\left(\frac{\overline V}{\underline V}\right)^3,\quad
Q_0=\frac{C_RT^2}4+\frac{10\overline V^3T}{m_T},\quad
N=(1-\lambda_+)C_0-Q_0>0.
$$

For a positive terminal deviation at $T$, bound it by the integral of $(v-\widehat V)_+$ plus $Td_0$. Apply Jensen to each power of degree 2 through 5 on a doubled interval, with constant $d_0$ on the extra interval. The coefficient ratio for degree $j$ is at most $(2T/m_T)^{j-1}(\overline V/\underline V)^{5-j}\le\lambda_+$. The extra term is at most $\lambda_+T\mathcal C(\underline V,d_0)$. For a negative deviation use $\mathcal C(\widehat V_T,d)\le 10\overline V^3d^2$ for $-\widehat V_T\le d\le0$. Allowing both bounds gives the following upper bound apart from $P_0$,

$$
-NE^2+(2Q_0z_0+a_0)E+Q_0z_0^2+a_0z_0+
10\lambda_+ T(\underline V+d_0)^3d_0^2.
$$

Maximize this quadratic by adding $(2Q_0z_0+a_0)^2/(4N)$ to the constant term. This eliminates dependence on the alternative control.

## Continuation

In the proof of S3, at $y=\widehat U_s$ for $T\le s\le R$ the derivative becomes

$$
\frac{m_t^5}{D_t}J_y(t,y)
=m_t^5 R'_t(y)-m_s^5 R'_s(y)+m_s^5 e_s^*,\qquad
e_s^*=\frac{\widehat V_s}{\widehat v_s}\varepsilon_s+
\left(\frac{\widehat V_s}{\widehat v_s}-1\right)
\left(\frac{4\widehat p_s}{m_s}-R'_s(y)\right).
$$

The program checks $|e_s^*|\le\epsilon R'_s(y)$ with $\epsilon<10^{-5}$, which also implies $L'\le1$. Since the logarithmic growth rate of the weighted marginal return is above 0.004, the sign of the derivative is correct when $|s-t|\ge\tau=-\log(1-\epsilon)/0.004$. In the remaining band only the error term can increase the bound. There $D_t/D_s\le e^{0.11\tau}$ and $m_s/m_t\le e^{0.04\tau}$ because $25\le m\le90$ and $0.045<r<0.11$. Substituting $dy=\widehat v_s\,ds$ and integrating over $t$ gives an upper bound

$$
2\tau\epsilon e^{0.31\tau}
\int_T^R e^{-0.045s}R'_s(\widehat U_s)\widehat v_s\,ds.
$$

For $y>\widehat U_R$ the constant extension gives $J_y\le0$ for $T\le t\le S$. Indeed $R'_R(y)\le c R'_R(\widehat U_R)$ with $c=2.5/x_R^*$ in A and $c=10^4 k_R/x_R^*$ in B. The code checks $90cR'_R(\widehat U_R)/(4\widehat p_R)<e^{0.010(R-S)}$ and a lower bound 0.010 for the logarithmic growth of the weighted marginal return on $[S,R]$. For $y<\widehat U_T$, $J_y\ge0$ by construction.

The terminal contribution $F(S,\widehat U_S)$ is at most $5e^{-0.045S}(900/25)^4\,10S$. Optimal operating profit is at most $1000K_t$ by the sales bound and $z(x)\le\max(1,x+\xi)$. As $K_0<6$ and $r-\dot K/K>0.031$, the additional tail allowance is

$$
6000e^{-0.031S}/0.031+10^5 e^{-0.045S}/0.045.
$$

The sum of the initial bound, the band contribution, $P_0$, the terminal contribution and the tail bounds the gain over spending $\widehat v^5$.

## Executing the simulated spending path

With spending $\widehat V^5$, the change in progress is bounded by $d(t)=\int_0^t|\widehat V-\widehat v|\,ds$. Integrating by parts with $\widehat p$ gives an upper bound on the extra loss through $S$,

$$
D_S\widehat p_Sd(S)+
\int_0^S D_t\left[|\varepsilon_t|d(t)+C_td(t)^2/2\right]dt.
$$

The convex cost remainder favors $\widehat V$. Through $T$ the program verifies $|R''|\le100$ and takes $C_t=100$. Thereafter both efficiencies exceed the lower bound $b_*$ in S4.2. Otherwise $b(T)^{0.8}\ge B_0^{0.8}+0.8\chi\underline V(1-b_*/\overline B)T>b_*^{0.8}$. For $a_*=8\chi b_*^{-0.8}$ the sales derivative bound gives $|\partial_y\log R'_t|\le a_*$. Hence $C_t=a_*R'_t(\widehat U_t)e^{a_*d(t)}$ suffices. Add the tail allowance again. Add this loss to the gain bound and subtract it from the certified lower bound on reference profit before forming the ratio. The denominator is positive in all four cases.
