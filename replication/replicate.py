"""Regenerate the paper's numerical exhibits and check the positive-shift results."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[variable] = '1'

import numpy as np
from scipy.interpolate import CubicSpline, PPoly
from scipy.integrate import solve_bvp
from scipy.optimize import brentq
from numpy.polynomial.legendre import leggauss
import model as M

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'replication' / 'data'
WELFARE = ROOT / 'numerical_rewrite' / 'welfare_initial_efficiency'
B0 = M.bad(.9) / 2


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def save(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def stored(s, chi, prior=False):
    m = M.Model(s, M.Bstd if prior else B0, chi)
    key = ('prior' if prior else 'delayed') + ('_low' if chi == 1.5 else '_high')
    with np.load(DATA / f'paths_{s:.2f}.npz', allow_pickle=False) as a:
        f = PPoly.construct_fast(a[key + '_c'], a[key + '_t'], axis=1, extrapolate=False)
    return m, f


def adoption(m, f):
    # At x=0 the derivative of willingness to pay is finite. A positive
    # solution starts at the crossing of B times P(0) through one.
    def gap(t):
        u, l = f(t)[:2]
        return np.log(m.cap * M.expit(l)) + M.a * u - m.lo
    return 0. if gap(0.) >= 0 else brentq(gap, 0., 50., xtol=1e-13)


def cev(m, f):
    # Independent quadratures using consumption levels and the Euler equation.
    t = np.unique(np.r_[f.x[f.x < 1200], 1200., adoption(m, f)])
    points, weights = leggauss(6)
    tt = (t[:-1, None] + np.diff(t)[:, None] * (points + 1) / 2).ravel()
    w = (np.diff(t)[:, None] * weights / 2).ravel() * np.exp(-M.lam * tt)
    z = f(tt)
    log_c = np.log(m.ref['c'])
    u = M.lam * (w @ (z[2] - log_c))
    r = m.dyn(tt, z, True)['r']
    u2 = f(0.)[2] - log_c + w @ (r - M.r0)
    return 100 * np.expm1(u), 100 * np.expm1(u2)


def solve(m, guess, T, tol=5e-7):
    """Spline starting values specify no extra boundary conditions."""
    grid = np.unique(np.r_[np.linspace(0, 5, 90), np.linspace(5, 40, 70),
                           np.linspace(40, 400, 165), np.linspace(400, T, int(T/5))])
    y = guess(grid)
    y[0] += (np.log(m.ref['k']) - y[0, 0]) * np.exp(-grid / 18)
    y[1] += (m.l0 - y[1, 0]) * np.exp(-grid * m.chi**.55 / (1.5 + .85 * m.b))
    with np.errstate(over='ignore', invalid='ignore', divide='ignore'):
        ans = solve_bvp(m.dyn, m.bc, grid, y, tol=tol, max_nodes=30000)
    if not ans.success or not np.all(np.isfinite(ans.y)):
        raise ArithmeticError((m.s, m.chi, m.b, m.cap, ans.message))
    return ans.sol


def long_run(m):
    e = m.end
    if e['dk'] > 0:
        k = y = c = w = np.inf
        price = 1 / ((1-M.a) * m.cap)
        elasticity = m.s
    else:
        k = e['k']
        y, c = k*e['yk'], k*e['ck']
        w = y*e['ls']
        price = M.price(e['x'], k, m.s)
        elasticity = M.sigma(e['x'], m.s)
    return dict(k=k, y=y, w=w, c=c, x=e['x'], ls=e['ls'], p=price, b=m.cap,
                elasticity=elasticity, gY=100*(M.gamma+e['dk']),
                gw=100*(M.gamma+e['dk']/m.s), gC=100*(M.gamma+e['dk']))


def point(m, f, year):
    t = float(year)
    if np.isinf(t):
        return long_run(m)
    v = m.dyn(t, f(t), True)
    v['elasticity'] = M.sigma(v['x'], m.s) if v['x'] > 0 else np.nan
    if v['x'] == 0:
        v['p'] = np.nan
    if t > 0:
        start = m.dyn(0., f(0.), True)
        for var, label in [('y','gY'), ('w','gw'), ('c','gC')]:
            v[label] = 100 * (M.gamma + np.log(v[var] / start[var]) / t)
    return v


def tables(out, refit):
    rows, growth = [], []
    grid = read(WELFARE / 'CEV.csv')
    for idx, (prior, s) in enumerate([(False,.9), (False,1.5), (True,.9), (True,1.5)]):
        for n, chi in enumerate([1.5,7.5], 1):
            m, f = stored(s, chi, prior)
            if refit:
                f = solve(m, f, f.x[-1], tol=2e-7)
            cv, eu = cev(m, f)
            expected = next(row for row in grid if row['chi']==chi and row['sigma_inf']==s
                            and abs(row['B0']-m.b)<1e-9)
            np.testing.assert_allclose([cv, eu], expected['CEV_percent'], atol=2e-4, rtol=0)
            np.testing.assert_allclose(m.bc(f(0.), f(f.x[-1])), 0, atol=1e-6)
            case = 'ABCD'[idx] + str(n)
            # At delayed adoption the first unit sells at marginal cost, 1/B(t).
            onset = np.nan if prior else adoption(m, f)
            ratio = np.nan if prior else m.b/point(m, f, onset)['b']
            row = dict(case=case, sigma_inf=s, chi=chi, B0=m.b, K0=m.ref['k'],
                       adoption_month=12*onset, price_ratio_at_adoption=ratio,
                       CEV_percent=cv, Euler_CEV_percent=eu)
            for year in [0, 1, 10, np.inf]:
                v = point(m, f, year)
                if year != 1:
                    key = str(year) if year != np.inf else 'limit'
                    row['price_ratio_' + key] = m.b * v['p']
                    for var in ('w','y','c'):
                        row[var + '_gap_pct_' + key] = 100*(v[var]/m.ref[var]-1)
                if year and not prior:
                    growth.append(dict(case=case, horizon=year, cost_ratio=m.b/v['b'],
                        markup=v['p']*v['b'], price_ratio=m.b*v['p'], x=v['x'],
                        sigma=v['elasticity'], labor_pct=100*v['ls'],
                        gY=v['gY'], gw=v['gw'], gC=v['gC']))
            rows.append(row)
    save(out / 'tables_2_3_S1_S2.csv', rows)
    save(out / 'table_S3.csv', growth)
    print('Eight transitions verified. CEV (%)', [round(float(v['CEV_percent']), 2) for v in rows])


def sensitivity(out, refit):
    rows = read(DATA / 'sensitivity.csv')
    assert len(rows)==70 and len({(v['sigma_inf'],v['chi'],v['Bbar']) for v in rows})==70
    computed = []
    paths = []
    with np.load(DATA / 'starts.npz', allow_pickle=False) as data:
        for i, row in enumerate(rows):
            s, c, bound = row['sigma_inf'], row['chi'], row['Bbar']
            m = M.Model(s,B0,c,bound)
            lr = long_run(m)
            np.testing.assert_allclose([lr['gY'],lr['gw'],m.ref['k'],M.bad(s)],
                [row[k] for k in ('gY_limit','gw_limit','K0','Bad')], atol=1e-9)
            if refit:
                vals=data[f'case_{i:02d}']
                f=solve(m, CubicSpline(vals[0],vals[1:],axis=1),vals[0,-1],tol=1e-7)
                check = dict(adoption_month=12*adoption(m, f))
                for t in (1,10):
                    v=point(m,f,t)
                    check.update({k+'_'+str(t):v[k] for k in ('gY','gw')})
                check.update(B_10=v['b'], sL_10=v['ls']*100, gC_10=v['gC'])
                for k, actual in check.items():
                    np.testing.assert_allclose(actual,row[k],rtol=1e-6,atol=2e-5,
                                               err_msg=f'grid row {i+1}, {k}')
                row.update(check)
                if s==1.5 and c==7.5 and round(bound) in (1175,1485):
                    t=np.arange(1001,dtype=float)
                    v=m.dyn(t,f(t),True)
                    rates={key:100*(M.gamma+np.diff(np.log(v[k])))
                           for k,key in zip('ywck',('gY','gw','gC','gK'))}
                    for j in range(1000):
                        paths.append(dict(Bbar=bound,year=j+1,**{k:vv[j] for k,vv in rates.items()},
                                          B=v['b'][j+1],sL=100*v['ls'][j+1]))
            computed.append({k:row[k] for k in ('sigma_inf','chi','Bbar','Bad','K0','adoption_month',
                                  'gY_1','gw_1','gY_10','gw_10','gC_10','sL_10','B_10','gY_limit','gw_limit')})
    if refit:
        paths.sort(key=lambda x:(x['Bbar'],x['year']))
        target=sorted(read(DATA / 'figure8.csv'),key=lambda x:(x['Bbar'],x['year']))
        assert len(target)==len(paths)==2000
        for k in target[0]:
            np.testing.assert_allclose([v[k] for v in paths],[v[k] for v in target],rtol=5e-6,atol=5e-5)
        save(out / 'figure8.csv',paths)
    save(out / 'sensitivity_70.csv',computed)
    base=[v for v in computed if round(v['Bbar'])==1361]
    save(out/'table_4.csv',[v for v in base if v['sigma_inf'] in (.9,1.5) and v['chi'] in (1.5,3.5,7.5)])
    save(out/'table_5.csv',[v for v in base if v['chi'] in (1.5,7.5)])
    save(out/'table_S4.csv',[v for v in computed if v['chi'] in (1.5,7.5)
          and v['sigma_inf'] in (.9,1.5) and round(v['Bbar']) in (1175,1361,1485)])
    # The appendix groups five research productivities in each row of Table S5.
    blocks = {}
    for row in computed:
        key = row['sigma_inf'], row['Bbar']
        blocks.setdefault(key, {})[row['chi']] = row
    chis = sorted({row['chi'] for row in computed})
    assert len(blocks) == 14 and len(chis) == 5
    table_s5 = []
    for s, bound in sorted(blocks, key=lambda k: (k[0] not in (.90, 1.50), *k)):
        group = blocks[s, bound]
        record = dict(sigma_inf=s, Bbar=bound)
        for chi in chis:
            for field in ('gY_10', 'gw_10'):
                record[f'{field}_chi_{chi}'] = group[chi][field]
        for field in ('gY_limit', 'gw_limit'):
            rates = {v[field] for v in group.values()}
            assert len(rates) == 1, (s, bound, field)
            record[field] = rates.pop()
        table_s5.append(record)
    save(out/'table_S5.csv', table_s5)
    pairs=read(DATA / 'matches.csv')
    for i in range(0,6,2):
        for k in ('gY_10','gw_10'):
            np.testing.assert_allclose(pairs[i][k],pairs[i+1][k],atol=1e-6)
    save(out/'table_R4.csv',pairs)
    print('Sensitivity grid checked (70 cases). Re-solved:', refit)


def welfare(out, refit):
    rows=read(WELFARE/'CEV.csv')
    assert len(rows)==len({(r['chi'],r['sigma_inf'],r['B0']) for r in rows})==1450
    assert max(abs(r['CEV_percent']-r['check_Euler_CEV_percent']) for r in rows)<1.e-4
    checks=read(WELFARE/'horizon_check.csv')
    assert len(checks)==126
    print('1,450 welfare points. Largest horizon change in pp:',
          max(abs(r['difference_pp']) for r in checks))
    if not refit:
        return
    results=[]
    for chi in (1.5,7.5):
        sigmas=sorted({r['sigma_inf'] for r in rows if r['chi']==chi})
        previous=stored(.90,chi,True)[1]
        for s in sigmas:
            block={r['B0']:r for r in rows if r['chi']==chi and r['sigma_inf']==s}
            anchor=min(block,key=lambda b:abs(b-M.Bstd))
            m=M.Model(s,anchor,chi)
            previous=solve(m,previous,1440.)
            for seq in ([anchor]+sorted([b for b in block if b<anchor],reverse=True),
                        sorted([b for b in block if b>anchor])):
                f=previous
                for b in seq:
                    m=M.Model(s,b,chi)
                    if b!=anchor:
                        f=solve(m,f,1440.)
                    cv,eu=cev(m,f)
                    np.testing.assert_allclose([cv,eu],block[b]['CEV_percent'],rtol=0,atol=.0003)
                    results.append(dict(chi=chi,sigma_inf=s,B0=b,CEV_percent=cv,check_Euler_CEV_percent=eu))
            print('Welfare grid',chi,s,len(results),flush=True)
    save(out/'welfare_1450.csv',results)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--solve',action='store_true',help='Refit eight transitions and 70 sensitivity cases')
    parser.add_argument('--welfare',action='store_true',help='Refit the 1,450-point welfare grid')
    parser.add_argument('--figures',action='store_true',help='Plot the stored numerical results')
    parser.add_argument('--output',type=Path,default=ROOT/'replication'/'output')
    args=parser.parse_args()
    for name,digest in json.loads((DATA/'checksums.json').read_text()).items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(f'Input changed: {name}')
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    tables(out,args.solve)
    sensitivity(out,args.solve)
    welfare(out,args.welfare)
    if args.figures:
        from plots import plot_all
        plot_all(out)
    print('Outputs:',out)


if __name__=='__main__':
    main()
