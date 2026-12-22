"""Figure 5 and Tables 3 and S2 from the eight archived monopoly grants.

No new equilibria are computed. Growth is measured after the discrete
repricing. The continued-competition path uses exactly the inherited stocks.
The former impact and welfare tables remain reproducible for the commented versions.
"""
import argparse
import math
import numpy as np
from matplotlib.ticker import FuncFormatter, NullLocator

from report_section5_comparisons import (
    CHIS, COMPLEMENTS_AND_UNIT, SUBSTITUTES, DATA, ROOT, activation_limits,
    REF, column, consumption_growth_axis, dates, format_axes, plot_transition,
    plt, read_json, read_rows, save, verify,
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


def long_run_level_gaps(pre, limit, consumption_gap, investment_share, gamma):
    """Recover Y and w relative to continued competition from limiting resource shares."""
    if math.isinf(consumption_gap):
        assert limit['output_effective_labor_growth'] > 0 and limit['wage_growth'] > gamma
        return math.inf, math.inf
    # Equal growth: per-effective-worker consumption converges to a finite level.
    # C/Y = 1 - I/Y - U/Y - M/Y and w/A = (wL/Y) Y/(AL).
    assert abs(limit['output_effective_labor_growth']) < 1e-10
    c_share = 1 - investment_share - limit['inference_output_share'] - limit['research_output_share']
    assert 0 < c_share < 1
    y = pre['consumption'] * (1 + consumption_gap/100) / c_share
    w = limit['labor_income_share'] * y
    return 100*(y/pre['output'] - 1), 100*(w/pre['wage'] - 1)


def welfare_bound(p, pre):
    """Initial efficiency threshold and upper bound on the CEV under complementarity (Appendix B.3)."""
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
            # Keep I/Y for the archived panels. The competitive AI price is constant.
            relative_price = price / pre['ai_service_price']
            rates[s, chi] = t, r, inv, relative_price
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
                print(f'Welfare under complementarity: B_W={threshold:.6f}, CEV at most {upper:.4%}')
            # Use the analytical price limit. Some paths are still converging at year 500.
            limit = stored[key]['analytical_monopoly_limits']
            price_path = (relative_price[0], relative_price[j], limit['ai_service_price']/pre['ai_service_price'])
            assert all(math.isfinite(x) and x > 0 for x in price_path)
            for when, value in zip(('0', '10'), price_path[:2]):
                assert math.isclose(value, stored[key]['observations'][when]['price_counterfactual_ratio'])
            level_gaps = long_run_level_gaps(pre, limit, consumption[2], asymptotes[1], gamma)
            results[s, chi] = (impact, growth, 0. if abs(change)<1e-10 else change,
                               [100*gr, 100*wr], gaps, years, consumption, ce, price_path, level_gaps)
            print(f'{s=}, {chi=}: K={k[0]:.3f}, r={r[0]:.2%}, I/Y={inv[0]:.2%}, '
                  f'dC={c[0]/pre["consumption"]-1:.2%}, R10={ten:.2%}, '
                  f'loss, C, U, M per Y-:', np.round(100*np.array(changes), 3))
    assert len(results) == len(welfare) == 8
    return results, (curves, limits, rates, balance, initial, rho)


def table(caption, label, columns, header, rows, notes, *, full_width=False):
    if full_width:
        begin = r'\begin{tabular*}{.96\textwidth}{@{\extracolsep{\fill}}' + columns + '@{}}'
        end = r'\end{tabular*}'
    else:
        begin, end = r'\begin{tabular}{' + columns + '}', r'\end{tabular}'
    return '\n'.join([
        '% Generated by scripts/report_grant_transition.py.',
        r'\begin{table}[H]', r'\centering',
        r'\caption{' + caption + '}', r'\label{tab:rewrite-' + label + '}',
        r'\small\setstretch{1.0}', r'\setlength{\tabcolsep}{5pt}',
        r'\renewcommand{\arraystretch}{1.09}', begin,
        r'\toprule', *header, r'\midrule', *rows, r'\bottomrule', end,
        r'\par\vspace{4pt}', r'\parbox{0.96\textwidth}{\footnotesize\emph{Notes.} ' + notes + '}',
        r'\end{table}', ''])


def levels_table(rows):
    """Table 3: the AI price ratio, then wage, output and consumption gaps at each horizon."""
    horizons = r'\shortstack{On\\impact} & \shortstack{Year\\10} & \shortstack{Long\\run}'
    return '\n'.join([
        '% Generated by scripts/report_grant_transition.py.',
        r'\begin{table}[H]', r'\centering',
        r'\caption{AI service prices, real wages, output, and consumption relative to continued competition}',
        r'\label{tab:rewrite-grant-qualitative}',
        r'\footnotesize\setstretch{1.0}', r'\setlength{\tabcolsep}{1.25pt}',
        r'\renewcommand{\arraystretch}{1.12}',
        r'\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}cc@{\hspace{7pt}}ccc'
        r'@{\hspace{9pt}}ccc@{\hspace{9pt}}ccc@{\hspace{9pt}}ccc@{}}',
        r'\toprule',
        r'& & \multicolumn{3}{c}{AI service price ratio} & \multicolumn{3}{c}{Real wage (\%)} & '
        r'\multicolumn{3}{c}{Output per worker (\%)} & \multicolumn{3}{c}{Consumption per person (\%)}\\',
        r'\cmidrule(lr){3-5}\cmidrule(lr){6-8}\cmidrule(lr){9-11}\cmidrule(lr){12-14}',
        r'$\sigma$ & $\chi$ & ' + ' & '.join([horizons]*4) + r'\\',
        r'\midrule', *rows, r'\bottomrule', r'\end{tabular*}', r'\par\vspace{4pt}',
        r'\parbox{\textwidth}{\footnotesize\emph{Notes.} The AI service price ratio is the monopoly price '
        r'divided by the competitive price. The remaining three groups report percentage differences '
        r'from continued competition. “On impact” refers to the instant after the grant. '
        r'The symbol $\infty$ denotes a ratio that grows without bound.}',
        r'\end{table}', ''])


def tables(results):
    tr, rel, util, levels = [], [], [], []
    prices = {}
    for (s, chi), values in sorted(results.items()):
        impact, growth, change, limits, gaps, years, consumption, ce, price_path, level_gaps = values
        price_ratio = price_path[-1]
        lead = [f'{s:.2f}', f'{chi:.1f}']
        tr.append(' & '.join(lead + [f'{v:.1f}' for v in impact] +
                             [f'{v:.2f}' for v in growth] +
                             [f'{change:+.2f}' if change else '0.00'] +
                             [f'{v:.2f}' for v in limits]) + r'\\')
        rel.append(' & '.join(lead + [f'{v:+.1f}' for v in gaps] +
                              ['---' if t is None else f'{t:.1f}' for t in years]) + r'\\')
        if prices and s not in prices:
            util.append(r'\addlinespace[2.5pt]')
            levels.append(r'\addlinespace[2.25pt]')
        prices.setdefault(s, price_ratio)
        assert math.isclose(prices[s], price_ratio, rel_tol=1e-10)
        output, wage = zip(impact, gaps, level_gaps)
        row = [f'${x:.3f}$' for x in price_path]
        for group in (wage, output, consumption):
            row.extend(r'$\infty$' if math.isinf(x) else f'${x:+.1f}$' for x in group)
        levels.append(' & '.join(lead + row) + r'\\')
        cells = lead + [f'{price_ratio:.3f}']
        cells.extend(r'\infty' if math.isinf(v) else f'{v:+.1f}' for v in consumption)
        cells.append(f'{ce:+.1f}')
        util.append(' & '.join(f'${value}$' for value in cells) + r'\\')
    yield 'grant_levels_prices', levels_table(levels)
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
        'AI service prices, consumption, and welfare under monopoly', 'welfare', 'ccrrrrr',
        [r'& & \multicolumn{1}{c}{Long-run AI} & \multicolumn{3}{c}{Consumption per person (\%)} & \\',
         r'\cmidrule(lr){4-6}',
         r'$\sigma$ & $\chi$ & \multicolumn{1}{c}{service price ratio} & \multicolumn{1}{c}{Impact} & '
         r'\multicolumn{1}{c}{Year 10} & \multicolumn{1}{c}{Long run} & CEV (\%)\\'],
        util, r'The price ratio is the long-run price of AI services under monopoly divided by the price '
        r'under continued competition. Consumption entries are percentage differences from the competitive path. '
        r'$\infty$ denotes an unbounded consumption ratio. A positive CEV favors monopoly.', full_width=True)


# Keys are (sigma, chi). Each path also has its own dash pattern in grayscale.
TRANSITION_STYLES = {
    (0.90, 1.5): ('#197467', (0, (2.0, 1.65))),
    (1.10, 1.5): ('#265C93', (0, (5.2, 1.6, 1.0, 1.6))),
    (1.10, 7.5): ('#265C93', (0, (7.0, 2.6))),
    (1.50, 1.5): ('#AF5415', '-'),
}


def plot_selected_transition(paths, limits, rates, balance, initial, discount):
    """Plot four verified transitions. Prices are relative to continued competition."""
    def pct(y, _):
        return f'{100*y:g}%'.replace('-', '−')

    # Include the theoretical limits among the right-hand tick marks. The last
    # point on a simulated path need not be close to its limiting growth rate.
    g, w = [round(100*x, 2) for x in limits[1.50]]
    r = round(100*balance[1.50][0], 2)
    scales = [
        ((-.87, 2.57), [-.5, 0, .5, 1, 1.5, 2, 2.5]),
        ((.276, 5.07), [.3, .5, 1, 1.5, 2, g, 4.5]),
        ((-.84, 2.20), [-.5, 0, .5, 1, 1.5, 2]),
        ((.28, 3.74), [.3, .5, 1, 1.5, w, 3.5]),
        ((1.44, 5.74), [2, 3, 4, 5]),
        ((3.26, 8.70), [3.5, 4, 5, 6, r, 8]),
        # Price ratios are in multiples of the competitive price.
        ((.72, 175), [1, 3, 10, 30, 100]),
        ((.008, 180), [.01, .1, 1, 10, 100]),
    ]
    fig, axes = plt.subplots(4, 2, figsize=(9.5, 10.75))
    fig.subplots_adjust(left=.089, right=.919, bottom=.063, top=.877,
                        hspace=.59, wspace=.31)
    names = ('Growth in output per worker', 'Real wage growth',
             'Interest rate', 'Relative price of AI services')
    periods = ([0, 2, 4, 6, 8, 10], [10, 100, 200, 300, 400, 500])
    for col, years in enumerate(periods):
        box = axes[0, col].get_position()
        fig.text((box.x0 + box.x1) / 2, .925, ('First decade', 'Years 10–500')[col],
                 ha='center', fontsize=13.5, weight='bold')
        for row, name in enumerate(names):
            ax = axes[row, col]
            j = 2*row + col
            format_axes(ax, f"{'ABCDEFGH'[j]}. {name}", years)
            ax.tick_params(labelsize=10.2)
            is_price = row == 3
            if is_price or (col and row < 2):
                ax.set_yscale('log')
                ax.yaxis.set_minor_locator(NullLocator())
                ax.set_title('Log scale', loc='right', fontsize=9.6,
                             fontstyle='italic', color='#4a5053', pad=8)
            bounds, ticks = scales[j]
            scale = 1 if is_price else 100
            ax.set_ylim(np.asarray(bounds)/scale)
            ax.set_yticks(np.asarray(ticks)/scale)
            ax.yaxis.set_major_formatter(FuncFormatter((lambda y, _: f'{y:g}') if is_price else pct))
            if row == 2:
                consumption_growth_axis(ax, discount)
            data, ends = (paths, limits) if row < 2 else (rates, balance)
            var = row % 2
            if is_price:
                ax.set_xlabel('Years since the grant', fontsize=11)
                ax.plot([years[0], years[-1]], [1, 1], color='#444444', lw=1.5, ls=':', zorder=2.9)
                for tick in ax.get_yticklabels():
                    if tick.get_text() == '1':
                        tick.set_fontweight('bold')
            elif col:
                for value in sorted({ends[s][var] for s, _ in TRANSITION_STYLES}):
                    ax.axhline(value, color=REF, lw=1.26, ls=':')
            else:
                ax.plot([0, 10], [initial[row]]*2, color=REF, lw=1.26, ls=':')
            if not col:
                base = 1 if is_price else initial[row]
                ax.set_xlim(-1, 10)
                ax.axvline(0, color='#bbb', lw=.75)
                ax.plot([-1, 0], [base, base], color=REF, lw=1.55)
                ax.plot(0, base, 'o', ms=4.9, mec=REF, mfc='white', zorder=8)
            for (sigma, chi), (color, pattern) in TRANSITION_STYLES.items():
                series = data[sigma, chi]
                t = series[0]
                mask = (t >= years[0]) & (t <= years[-1])
                v = series[3 if is_price else var+1][mask]
                assert bounds[0] < scale*v.min() and scale*v.max() < bounds[1], name
                ax.plot(t[mask], v, color=color, ls=pattern, lw=1.95,
                        label=rf'$\sigma={sigma:.2f},\ \chi={chi:.1f}$')
                if not col:
                    ax.plot(0, v[0], 'o', ms=4.7, mec='white', mew=.45, mfc=color, zorder=7)
    lines, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(lines, labels, loc='upper center', ncol=4, frameon=False,
               fontsize=11.05, columnspacing=1.2, handlelength=3.7, handletextpad=.5)
    save(fig, 'grant_transition_selected')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify the stored tables without writing files.')
    parser.add_argument('--archived-figures', action='store_true',
                        help='Also regenerate the two figures in the commented Section 5.2.')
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
        plot_selected_transition(*series)
        if args.archived_figures:
            for group, suffix in ((COMPLEMENTS_AND_UNIT, 'complements'), (SUBSTITUTES, 'substitutes')):
                plot_transition(group, 'grant_rates_investment_'+suffix, *series)


if __name__ == '__main__':
    main()
