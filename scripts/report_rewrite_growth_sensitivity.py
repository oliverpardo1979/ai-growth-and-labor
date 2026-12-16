"""Report monopoly growth limits and first-decade log changes from stored paths."""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'numerical_rewrite'
SOURCE = 'rsi_chi_7_5'  # Online Appendix S6 only.
GRANT = 'competitive_to_monopoly_chi_7_5'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def ces_reference(p):
    """Match Z and both marginal products at the competitive pre-grant bundle."""
    base = read_json(DATA / GRANT / 'competitive_reference.json')['sigma_1_50']
    other = read_json(DATA / 'competitive_to_monopoly_chi_1_5' / 'competitive_reference.json')
    assert base == other['sigma_1_50']
    assert math.isclose(base['ai_service_price'] * base['capability'], 1.0)
    assert math.isclose(base['interest_rate'], p['discount'] + p['labor_productivity_growth'])
    a = p['alpha']
    x = base['ai_services']
    h = p['initial_labor_productivity'] * p['initial_population']
    z = (base['output'] / base['capital']**a)**(1 / (1 - a))
    s = base['ai_revenue_output_share'] / (1 - a)
    w = p['omega_x']
    assert math.isclose(z, ((1 - w) * h**(1/3) + w * x**(1/3))**3)
    assert math.isclose(s, w * (x / z)**(1/3))
    return dict(H=h, X=x, Z=z, s=s)


def limit(p, sigma, bound, weight=None, reference=None):
    """Analytical rates for sigma > 1, with continuity used only to draw the boundary."""
    if sigma <= 1:
        raise ValueError('This comparison requires substitutes.')
    a = p['alpha']
    gamma, cost = p['labor_productivity_growth'], p['discount'] + p['depreciation']
    theta = (1 - a) / a
    w = p['omega_x'] if weight is None else weight
    scale = 1.0
    if reference is not None:
        scale = reference['Z'] / reference['X']
        w = reference['s']
    z_over_x = scale * w**(sigma / (sigma - 1))
    threshold = ((cost + gamma) / a)**(1 / theta) / ((1 - a)**2 * z_over_x)
    gross = a * ((1 - a)**2 * bound * z_over_x)**theta
    # Independent check using distance to the critical efficiency level.
    assert math.isclose(gross, (cost + gamma) * (bound / threshold)**theta, rel_tol=1e-12)
    premium = max(0.0, gross - cost - gamma)
    return dict(bound=bound, threshold=threshold, growth=gamma + premium,
                wage_growth=gamma + premium / sigma,
                regime='AI-dominated' if bound > threshold else
                       'labor-bottleneck' if bound < threshold else 'boundary')


def cutoffs(p, bound, target, ref):
    """Invert the zero-labor-share return at the boundary or a higher annual rate."""
    a = p['alpha']
    z_over_x = ((p['discount'] + p['depreciation'] + target) / a)**(a / (1 - a))
    z_over_x /= (1 - a)**2 * bound

    def elasticity(w, scale):
        return 1 + math.log(w) / math.log(z_over_x / (scale * w))

    return dict(target=target, sigma=elasticity(p['omega_x'], 1.0),
                normalized_sigma=elasticity(ref['s'], ref['Z'] / ref['X']),
                weight_at_sigma_1_5=z_over_x**(1/3))


COMPLEMENTS_AND_UNIT = (0.90, 1.00)
SUBSTITUTES = (1.10, 1.50)


def activation_limits(p, sigma, bound):
    """Annual growth limits for the stored bounded-efficiency transitions."""
    if sigma > 1:
        rates = limit(p, sigma, bound)
        return rates['growth'], rates['wage_growth']
    gamma = p['labor_productivity_growth']
    if sigma < 1:
        # The positive-labor-share construction requires Bbar > B(sigma).
        a = p['alpha']
        threshold = (((p['discount'] + gamma + p['depreciation']) / a)**(a / (1 - a))
                     / ((1 - a)**2 * p['omega_x']**(sigma / (sigma - 1))))
        if bound <= threshold:
            raise ValueError('The complementarity case is outside the stated condition.')
    return gamma, gamma


def decade(p, bound):
    """Read the two endpoints, expressed per unit of effective labor."""
    result = []
    gamma = p['labor_productivity_growth']
    for directory in ['rsi_chi_1_5', SOURCE]:
        design = read_json(DATA / directory / 'scenario.json')
        chi = design['parameters']['chi']
        assert design['parameters'] == dict(p, chi=chi) and design['frontier'] == bound
        with (DATA / directory / 'equilibrium_paths.csv').open(newline='') as f:
            endpoints = {(float(r['sigma']), float(r['time'])): r for r in csv.DictReader(f)
                         if float(r['time']) in (0, 10)}
        for sigma in COMPLEMENTS_AND_UNIT + SUBSTITUTES:
            first, last = endpoints[sigma, 0], endpoints[sigma, 10]

            def change(key):
                return math.log(float(last[key]) / float(first[key])) / 10

            y = gamma + change('output_effective_labor')
            wage = gamma + change('wage_productivity')
            assert math.isclose(wage - y, change('labor_income_share'), abs_tol=1e-12)
            gy, gw = activation_limits(p, sigma, bound)
            shares = [float(r['labor_income_share']) for r in (first, last)]
            result.append(dict(sigma=sigma, chi=chi, output_decade=y, wage_decade=wage,
                               output_limit=gy, wage_limit=gw,
                               ai_share=[float(r['ai_revenue_output_share']) for r in (first, last)],
                               labor_share=shares, labor_share_change_pp=100 * (shares[1] - shares[0])))
    return sorted(result, key=lambda row: (row['sigma'], row['chi']))


def build():
    source = DATA / GRANT / 'scenario.json'
    scenario = read_json(source)
    p, bound = scenario['parameters'], scenario['frontier']
    ref = ces_reference(p)
    bounds = [1000.0, bound, 1500.0, 2000.0]
    rows = []
    for sigma in (1.45, 1.50, 1.55, 1.60, 2.00):
        cells = [limit(p, sigma, b) for b in bounds]
        rows.append(dict(sigma=sigma, threshold=cells[0]['threshold'], cells=cells))
    assert math.isclose(bound / rows[1]['threshold'], 1.1)
    return dict(source=source.relative_to(ROOT).as_posix(), parameters=p, bounds=bounds,
                rows=rows, reference=ref, reference_source=f'{GRANT}/competitive_reference.json',
                first_decade=decade(p, bound),
                cutoffs=[cutoffs(p, bound, g, ref) for g in (p['labor_productivity_growth'], .10)],
                units='Growth rates and shares are fractions. Labor share changes are in percentage points.',
                scope='Monopoly growth limits and competitive CES reference (B.4). First-decade data refer to S6.')


def render(report):
    lines = [r'% Generated by scripts/report_rewrite_growth_sensitivity.py.',
             r'\begin{table}[H]', r'\centering',
             r"\caption{Growth and labor's income share after the introduction of RSI under monopoly}",
             r'\label{tab:rewrite-first-decade}', r'\small\setstretch{1.0}',
             r'\setlength{\tabcolsep}{4pt}', r'\renewcommand{\arraystretch}{1.10}',
             r'\begin{tabular}{ccrrrrr}', r'\toprule',
             r'& & \multicolumn{3}{c}{First ten years} & \multicolumn{2}{c}{Long run}\\',
             r'$\sigma$ & $\chi$ & Output per worker & Real wage & $\Delta$ labor share (pp) '
             r'& Output per worker & Real wage\\', r'\midrule']
    for row in report['first_decade']:
        values = [f"{row['sigma']:.2f}", f"{row['chi']:.1f}"]
        values.extend(f"{100 * row[k]:.2f}" for k in ('output_decade', 'wage_decade'))
        change = row['labor_share_change_pp']
        values.append('$%+.2f$' % change if abs(change) >= 0.005 else '0.00')
        values.extend(f"{100 * row[k]:.2f}" for k in ('output_limit', 'wage_limit'))
        lines.append(' & '.join(values) + r'\\')
    lines += [r'\bottomrule', r'\end{tabular}', r'\par\vspace{4pt}',
              r'\parbox{0.96\textwidth}{\footnotesize\emph{Notes.} '
              r'Growth rates are annual percentages. First-decade growth is the log change '
              r'from year 0 to year 10 divided by ten and multiplied by 100. '
              r"The change in labor's share is its value in year 10 minus its initial value, "
              r'in percentage points (pp). Long-run growth rates are the limits '
              r'in Proposition~\ref{prop:rewrite-equilibrium-regimes}. '
              r'All eight economies use the upper bound in Table~\ref{tab:rewrite-rsi-parameters}.}',
              r'\end{table}', '']
    return '\n'.join(lines)


def plot(report):
    import matplotlib.pyplot as plt
    import numpy as np

    p, ref = report['parameters'], report['reference']
    base = report['bounds'][1]
    sigmas = np.linspace(1.44, 1.60, 801)
    colors = ['#25588C', '#006F60', '#B44918', '#764678']
    styles = ['--', '-', (0, (1.2, 1.5)), '-.']
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'pdf.fonttype': 42, 'mathtext.fontset': 'dejavusans'})

    def pair():
        fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.4))
        fig.subplots_adjust(left=.086, bottom=.18, right=.979, top=.76, wspace=.29)
        for ax in axes:
            ax.set_yscale('log')
            ax.set_yticks([1, 2, 5, 10, 20, 50, 100], ['1', '2', '5', '10', '20', '50', '100'])
            ax.set_ylim(.84, 134)
            ax.set_xticks([1.45, 1.50, 1.55, 1.60], ['1.45', '1.50', '1.55', '1.60'])
            ax.set_xlim(sigmas[0], sigmas[-1])
            ax.minorticks_off()
            ax.grid(axis='y', color='#D8DEE3', linewidth=.6)
            ax.set_axisbelow(True)
            ax.tick_params(width=.65, length=3)
            ax.set_xlabel(r'Elasticity of substitution ($\sigma$)')
        axes[0].set_ylabel('Annual growth (%)')
        return fig, axes

    def mark(ax, x, y):
        ax.scatter(x, y * 100, c='#142A3C', edgecolors='white', s=35, linewidths=.8, zorder=6)

    def save(fig, name):
        path = ROOT / 'figures_rewrite' / (name + '.pdf')
        fig.savefig(path, metadata={'CreationDate': None, 'ModDate': None})
        plt.close(fig)

    fig, axes = pair()
    for ax, k, title in zip(axes, ('growth', 'wage_growth'), ('A. Output per worker', 'B. Real wage')):
        ax.set_title(title, size=11)
        for i, b in enumerate(report['bounds']):
            ys = [100 * limit(p, s, b)[k] for s in sigmas]
            ax.plot(sigmas, ys, color=colors[i], ls=styles[i], lw=2 if i == 1 else 1.65,
                    label=r'$\overline{B}$ = ' + f'{b:,.0f}')
        mark(ax, 1.5, limit(p, 1.5, base)[k])
    fig.legend(*axes[0].get_legend_handles_labels(), ncol=4, loc='upper center', frameon=False)
    save(fig, 'growth_sensitivity')

    fig, (left, right) = pair()
    weights = np.linspace(.08, .13, 501)
    left.set_title('A. AI weight at ' + r'$\sigma=1.50$', size=11)
    left.set_xticks([.08, .09, .10, .11, .12, .13], ['.08', '.09', '.10', '.11', '.12', '.13'])
    left.set_xlim(weights[0], weights[-1])
    left.set_xlabel(r'Weight on AI services ($\omega_X$)')
    left.plot(weights, [100 * limit(p, 1.5, base, weight=w)['growth'] for w in weights],
              color=colors[1], lw=2)
    right.set_title('B. Elasticity of substitution', size=11)
    for i, label, anchor in [(1, 'Original CES', None), (2, 'Normalized CES', ref)]:
        right.plot(sigmas, [100 * limit(p, s, base, reference=anchor)['growth'] for s in sigmas],
                   color=colors[i], ls='-' if i == 1 else '--', label=label, lw=1.85)
    for ax, x in [(left, p['omega_x']), (right, 1.5)]:
        mark(ax, x, limit(p, 1.5, base)['growth'])
    fig.legend(*right.get_legend_handles_labels(), ncol=2, loc='upper center', frameon=False)
    save(fig, 'ces_sensitivity')


if __name__ == '__main__':
    report = build()
    output = DATA / 'growth_sensitivity'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'analytical_rates.json').write_text(json.dumps(report, indent=2) + '\n',
                                                  encoding='utf-8', newline='\n')
    (ROOT / 'sections_rewrite/first_decade_growth.tex').write_text(
        render(report), encoding='utf-8', newline='\n')
    plot(report)
