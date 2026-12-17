"""Figures 5--6 and Tables 3 and S2 from the eight archived monopoly grants.

No new equilibria are computed. Growth is measured after the discrete
repricing. The continued-competition path uses exactly the inherited stocks.
The archived impact table remains reproducible for the commented version of Section 5.2.
"""
import argparse
import math
import numpy as np

from report_section5_comparisons import (
    CHIS, COMPLEMENTS_AND_UNIT, SUBSTITUTES, DATA, ROOT, activation_limits,
    column, dates, plot_transition, plt, read_json, read_rows, verify,
)


def recovery(t, ratio):
    """First crossing of the contemporaneous competitive level on the saved mesh."""
    k = np.flatnonzero(ratio >= 1)
    if not len(k):
        return None
    j = k[0]
    assert j and ratio[j] > ratio[j-1]
    return t[j-1] + (1-ratio[j-1]) * (t[j]-t[j-1]) / (ratio[j]-ratio[j-1])


def consumption_gaps(c, j, pre, case):
    """Compare consumption per effective worker at common dates, including the right limit at zero."""
    baseline = pre['consumption']
    assert math.isclose(case['competitive_initial_consumption'], baseline, rel_tol=1e-10)
    stage = case['stages']['long']
    if case['monopoly_growth'] > case['competitive_growth']:
        limit = math.inf
    else:
        assert case['monopoly_growth'] == case['competitive_growth']
        # For equal limiting growth rates use the full welfare solution, not the plotted endpoint.
        limit = 100 * math.expm1(stage['terminal_log_ratio'])
        assert math.isclose(limit, 100 * math.expm1(case['stages']['refined']['terminal_log_ratio']),
                            abs_tol=1e-5)
    return 100*(c[0]/baseline-1), 100*(c[j]/baseline-1), limit


def welfare_bound(p, pre):
    """Initial efficiency threshold and upper bound on lambda from the proof of Proposition 5."""
    s, a = pre['sigma'], p['alpha']
    assert 0 < s < 1
    rate = p['depreciation'] + p['discount'] + p['labor_productivity_growth']
    v = (1-a)*(a/rate)**(a/(1-a))
    s_min = (1-s)/(1-a*s)
    threshold = (p['omega_x']**s/(1-(1-s_min)**s))**(1/(1-s))/v
    z_star = ((1-s_min)/(1-p['omega_x']))**(s/(1-s))
    beta = p['discount'] - p['population_growth']
    bound = (beta*pre['capital']+v*z_star)/pre['consumption']-1
    return threshold, bound


def summarize():
    curves, limits, rates, balance, results = {}, {}, {}, {}, {}
    inherited, common, initial = {}, None, None
    welfare = read_json(DATA / 'welfare_comparison/welfare_results.json')['cases']
    for chi in CHIS:
        folder = DATA / ('competitive_to_monopoly_chi_' + str(chi).replace('.', '_'))
        manifest = read_json(folder / 'paths_manifest.json')
        csv = folder / 'equilibrium_paths.csv'
        verify(csv, manifest['csv_sha256'])
        p, bound = manifest['parameters'], manifest['frontier']
        scenario = read_json(folder / 'scenario.json')
        assert scenario['status'] == 'numerically_admitted' and p['chi'] == chi
        assert scenario['parameters'] == p and scenario['frontier'] == bound
        if common is None:
            common = p, bound, scenario['initial_capability']
        assert (p, bound, scenario['initial_capability']) == (dict(common[0], chi=chi), *common[1:])
        a, d, n = p['alpha'], p['depreciation'], p['population_growth']
        rho, gamma = p['discount'], p['labor_productivity_growth']
        before = read_json(folder / 'competitive_reference.json')
        stored = read_json(folder / 'comparison_summary.json')
        for key, pre in before.items():
            s = pre['sigma']
            assert inherited.setdefault(s, pre) == pre
            case, = [w for w in welfare if w['chi'] == chi and w['sigma'] == s]
            assert case['numerically_verified'] and pre['pre_event_research_available']
            rows = read_rows(csv, s)
            t = dates(rows)
            j, = np.flatnonzero(t == 10)
            assert t[-1] == 500 and len(t) == manifest['points_per_scenario']
            def get(name):
                return column(rows, name)
            y, w = get('output_effective_labor'), get('wage_productivity')
            k, c = get('capital_effective_labor'), get('consumption_effective_labor')
            r, price = get('net_interest'), get('ai_service_price')
            u, m = get('inference_output_share'), get('research_output_share')
            sl = get('labor_income_share')
            gy, gw = get('output_per_person_growth'), get('wage_growth')
            gk = get('capital_effective_labor_growth') + n + gamma
            inv = 1 - c/y - u - m
            np.testing.assert_allclose(gy, gamma + get('output_effective_labor_growth'), atol=1e-12)
            np.testing.assert_allclose(w/y, sl, atol=1e-11, rtol=0)
            np.testing.assert_allclose(inv, (gk+d)*k/y, atol=1e-10, rtol=0)
            np.testing.assert_allclose(r, a*y/k-d, atol=1e-10, rtol=0)
            np.testing.assert_allclose([pre['interest_rate'], pre['capital_output_ratio'],
                                        pre['ai_service_price'], pre['research_output_share']],
                                       [rho+gamma, a/(rho+gamma+d), 1/pre['capability'], 0])
            np.testing.assert_allclose([k[0], get('capability_frontier_ratio')[0]*bound,
                                        case['initial_capital'], case['initial_capability']],
                                       [pre['capital'], pre['capability']]*2, rtol=1e-11)
            gr, wr = activation_limits(p, s, bound)
            np.testing.assert_allclose([case['monopoly_growth'], case['competitive_growth']], [gr, gamma])
            assert limits.setdefault(s, (gr, wr)) == (gr, wr)
            curves[s, chi] = t, gy, gw
            # The saved series is per unit of effective labor. Restore labor productivity
            # growth to obtain consumption growth per person on each smooth path.
            gc = gamma + get('consumption_effective_labor_growth')
            np.testing.assert_allclose(gc, r-rho, rtol=0, atol=1e-10)
            rates[s, chi] = t, r, inv
            asymptotes = (rho+gr, (n+gr+d)*a/(rho+gr+d))
            assert balance.setdefault(s, asymptotes) == asymptotes
            i0 = (n+gamma+d)*pre['capital_output_ratio']
            base = gamma, gamma, rho+gamma, i0
            if initial is None:
                initial = base
            np.testing.assert_allclose(initial, base)
            # Measure *all* terms of the investment decomposition in units of pre-grant output.
            yref = pre['output']
            changes = (1-y[0]/yref, (c[0]-pre['consumption'])/yref,
                       u[0]*y[0]/yref-pre['inference_output_share'], m[0]*y[0]/yref)
            assert math.isclose(sum(changes), i0-inv[0]*y[0]/yref, abs_tol=1e-10)
            assert gk[0] < 0 and inv[0] < i0 and m[0] > 0
            assert price[0] > pre['ai_service_price'] and np.all(np.diff(price)<0)
            assert np.all(np.diff(price/w)<0)
            ten = rho+gamma+math.log(c[j]/c[0])/10
            assert abs(ten - np.trapezoid(r[:j+1], t[:j+1])/10) < 1e-8
            impact, growth, gaps, years = [], [], [], []
            for v, ref, name in ((y, yref, 'output'), (w, pre['wage'], 'wage')):
                ratio = v/ref
                assert ratio[0] < 1
                hit = recovery(t, ratio)
                checked = stored[key]['first_recovery_year'][name+'_counterfactual_ratio']
                assert (hit is None and checked is None) or math.isclose(hit, checked, abs_tol=1e-7)
                impact.append(100*(ratio[0]-1))
                growth.append(100*gamma+10*math.log(v[j]/v[0]))
                gaps.append(100*(ratio[j]-1))
                years.append(hit)
            assert math.isclose(growth[1]-growth[0], 10*math.log(sl[j]/sl[0]), abs_tol=1e-10)
            change = 100*(sl[j]-sl[0])
            ce = 100*case['stages']['long']['consumption_equivalent']
            consumption = consumption_gaps(c, j, pre, case)
            if s < 1:
                threshold, upper = welfare_bound(p, pre)
                assert pre['capability'] > threshold and ce <= 100*upper < 0
                print(f'Proposition 5: B_W={threshold:.6f}, lambda at most {upper:.4%}')
            results[s, chi] = (impact, growth, 0. if abs(change)<1e-10 else change,
                               [100*gr, 100*wr], gaps, years, consumption, ce)
            print(f'{s=}, {chi=}: K={k[0]:.3f}, r={r[0]:.2%}, I/Y={inv[0]:.2%}, '
                  f'dC={c[0]/pre["consumption"]-1:.2%}, R10={ten:.2%}, '
                  f'loss, C, U, M per Y-:', np.round(100*np.array(changes), 3))
    assert len(results) == len(welfare) == 8
    return results, (curves, limits, rates, balance, initial, rho)


def table(caption, label, columns, header, rows, notes):
    return '\n'.join([
        '% Generated by scripts/report_grant_transition.py.',
        r'\begin{table}[H]', r'\centering',
        r'\caption{' + caption + '}', r'\label{tab:rewrite-' + label + '}',
        r'\small\setstretch{1.0}', r'\setlength{\tabcolsep}{5pt}',
        r'\renewcommand{\arraystretch}{1.09}', r'\begin{tabular}{' + columns + '}',
        r'\toprule', *header, r'\midrule', *rows, r'\bottomrule', r'\end{tabular}',
        r'\par\vspace{4pt}', r'\parbox{0.96\textwidth}{\footnotesize\emph{Notes.} ' + notes + '}',
        r'\end{table}', ''])


def tables(results):
    tr, rel, util = [], [], []
    for (s, chi), (impact, growth, change, limits, gaps, years, consumption, ce) in sorted(results.items()):
        lead = [f'{s:.2f}', f'{chi:.1f}']
        tr.append(' & '.join(lead + [f'{v:.1f}' for v in impact] +
                             [f'{v:.2f}' for v in growth] +
                             [f'{change:+.2f}' if change else '0.00'] +
                             [f'{v:.2f}' for v in limits]) + r'\\')
        rel.append(' & '.join(lead + [f'{v:+.1f}' for v in gaps] +
                              ['---' if t is None else f'{t:.1f}' for t in years]) + r'\\')
        cells = [r'$\infty$' if math.isinf(v) else f'{v:+.1f}' for v in consumption]
        util.append(' & '.join(lead + cells + [f'{ce:+.1f}']) + r'\\')
    yield 'grant_growth', table(
        'The impact of monopoly rights and subsequent growth', 'grant-decade', 'ccrrrrrrr',
        [r'& & \multicolumn{2}{c}{Impact} & \multicolumn{3}{c}{First ten years} & \multicolumn{2}{c}{Long run}\\',
         r'\cmidrule(lr){3-4}\cmidrule(lr){5-7}\cmidrule(lr){8-9}',
         r'$\sigma$ & $\chi$ & Output & Wage & Output & Wage & $\Delta$ labor share & Output & Wage\\'],
        tr, r'Output is per worker. Impact is the percentage change from just before to just after the grant. '
        r'The next two columns report annual growth rates in percent, measured as ten times the log change '
        r'from just after the grant to year 10. The change in the labor share over this interval is in percentage points. '
        r'The last two columns report annual growth rates in percent from Proposition~\ref{prop:rewrite-equilibrium-regimes}.')
    yield 'grant_recovery', table(
        'Output per worker and wages relative to continued competition', 'market-growth', 'ccrrrr',
        [r'& & \multicolumn{2}{c}{Gap at year 10 (\%)} & \multicolumn{2}{c}{Years to parity}\\',
         r'\cmidrule(lr){3-4}\cmidrule(lr){5-6}',
         r'$\sigma$ & $\chi$ & Output per worker & Wage & Output per worker & Wage\\'],
        rel, r'The gap is the percentage difference relative to continued competition at the same date. '
        r'Parity is the first time the monopoly path reaches the competitive path. '
        r'A dash indicates that the paths do not meet within 500 years.')
    yield 'grant_consumption_welfare', table(
        'Consumption and welfare under monopoly relative to continued competition', 'welfare', 'ccrrrr',
        [r'& & \multicolumn{3}{c}{Consumption per person (\%)} & Consumption\\',
         r'\cmidrule(lr){3-5}',
         r'$\sigma$ & $\chi$ & Impact & Year 10 & Long run & equivalent (\%)\\'],
        util, r'The first three outcome columns report the percentage difference in consumption per person '
        r'relative to continued competition immediately after the grant, in year 10, and in the limit. '
        r'$\infty$ means that the ratio of monopoly to competitive consumption grows without bound. '
        r'The final column reports $100\lambda$ from equation~\eqref{eq:rewrite-welfare-equivalent}. '
        r'Positive values favor monopoly.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify the stored tables without writing files.')
    args = parser.parse_args()
    values, series = summarize()
    for name, source in tables(values):
        path = ROOT / 'sections_rewrite' / (name+'.tex')
        if args.check:
            if path.read_text(encoding='utf-8') != source:
                raise ValueError(f'Stale table {name}')
        else:
            path.write_text(source, encoding='utf-8', newline='\n')
    if not args.check:
        plt.rcParams.update({'font.family': 'DejaVu Serif', 'font.size': 10,
                             'mathtext.fontset': 'dejavuserif', 'pdf.fonttype': 42})
        for group, suffix in ((COMPLEMENTS_AND_UNIT, 'complements'), (SUBSTITUTES, 'substitutes')):
            plot_transition(group, 'grant_rates_investment_'+suffix, *series)


if __name__ == '__main__':
    main()
