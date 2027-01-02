"""Plot Figures 7–10 and the archived consumption example. Run replicate.py --figures."""
import subprocess
import sys

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

from replicate import DATA, WELFARE, B0, adoption, read, stored
import model as M

BLUE, RUST = '#145480', '#b6481d'
STYLES = [(BLUE, '-'), (RUST, '--')]
YEARS = [0, 1, 3, 10, 30, 100, 300, 1000]


def save(fig, out, n):
    fig.savefig(out / f'figure_{n}.pdf', metadata={'CreationDate': None})
    plt.close(fig)


def time_axis(ax, ticks):
    ax.set_xscale('function', functions=(np.log1p, np.expm1))
    ax.set_xticks(ticks, [str(v) for v in ticks])
    ax.set_xlim(ticks[0], ticks[-1])
    ax.grid(axis='y', alpha=.2)
    ax.set_axisbelow(True)


def transitions(out, s, n):
    fig, axes = plt.subplots(4, 2, figsize=(10.5, 11.7), layout='constrained')
    ax = axes.ravel()
    titles = ['Growth in output per worker (%)', 'Wage growth (%)',
              'Interest rate / consumption growth (%)', 'Elasticity of substitution',
              'Output per worker (%)', 'Real wage (%)', 'Consumption per person (%)',
              'Capital per worker (%)']
    ticks = ([[0,1,3,8,20], [-1,0,1,3,10], [0,1,3,7,16], [-1,0,1,4,12]] if s < 1
             else [[0,1,3,12,50], [-2,0,1,5,20], [-2,0,1,6,30], [-3,-1,0,1,4,16]])
    for i, a in enumerate(ax):
        time_axis(a, YEARS if i < 4 else [0,.5,1,2,3,5,8,10,12])
        a.set_title('ABCDEFGH'[i]+'. '+titles[i], loc='left')
        if i != 3:
            a.axhline([100*M.gamma,100*M.gamma,100*M.r0,0,0,0,0,0][i], color='.4', ls=':')
        if i >= 4:
            a.set_yscale('function', functions=(np.arcsinh,np.sinh))
            a.set_yticks(ticks[i-4], [str(t) for t in ticks[i-4]])
        if i in (2,3,6,7):
            a.set_xlabel('Years since the grant')
    ax[2].secondary_yaxis('right', functions=(lambda r: r-100*M.rho, lambda g: g+100*M.rho))
    ax[3].set_yscale('log')
    ax[3].set_yticks([.8,1,1.5,2,3,4], ['0.8','1','1.5','2','3','4'])
    ax[3].set_ylim(.8,4)
    ax[3].minorticks_off()
    ax[3].axhspan(.8, 1, color='#d8e9df', alpha=.7)
    for chi, (color, ls) in zip((1.5,7.5), STYLES):
        m, f = stored(s,chi)
        start = adoption(m,f)
        # One-sided derivatives on either side of the adoption date.
        h = 1e-5
        t = np.unique(np.r_[np.expm1(np.linspace(0,np.log1p(1000),2100)),
                            np.linspace(0,12,1201),start-2*h,start+h])
        z = m.dyn(t,f(t),True)
        z1 = m.dyn(t+h,f(t+h),True)
        rates = [100*(M.gamma+np.log(z1[k]/z[k])/h) for k in ('y','w')]
        elasticity = np.where(z['x'] > 0, M.sigma(z['x'],s), np.nan)
        series = rates + [100*z['r'],elasticity]
        series += [100*(z[k]/m.ref[k]-1) for k in ('y','w','c','k')]
        for i, values in enumerate(series):
            show = t <= (1000 if i<4 else 12)
            ax[i].plot(t[show],values[show],color=color,ls=ls,label=rf'$\chi={chi}$')
            if i == 3:
                below = np.flatnonzero(values<=4)
                if len(below):
                    ax[i].plot(t[below[0]],4,marker='^',color=color,clip_on=False)
            else:
                ax[i].plot(start,values[np.searchsorted(t,start)],'o',mfc='white',mec=color,ms=5)
    ax[0].legend(ncol=2, frameon=False)
    save(fig,out,n)


def sensitivity(out):
    data = read(DATA/'figure8.csv')
    fig, axes = plt.subplots(3,2, figsize=(10,8),layout='constrained')
    keys = ('gY','gw','gC','gK','B','sL')
    titles = ['Growth in output per worker (%)','Wage growth (%)',
              'Growth in consumption per person (%)','Growth in capital per worker (%)',
              'AI efficiency','Labor’s income share (%)']
    for i,a in enumerate(axes.ravel()):
        time_axis(a,YEARS[1:])
        a.axvspan(1,10,color=BLUE,alpha=.07)
        a.set_title('ABCDEF'[i]+'. '+titles[i],loc='left')
        for b,(color,ls) in zip(sorted({v['Bbar'] for v in data}),STYLES):
            rows = [v for v in data if v['Bbar']==b]
            a.plot([v['year'] for v in rows],[v[keys[i]] for v in rows],
                   color=color,ls=ls,label=rf'$\overline{{B}}={b:,.0f}$')
    axes[0,0].legend(frameon=False)
    fig.supxlabel('Years since the monopoly grant')
    save(fig,out,9)


def welfare(out):
    rows = read(WELFARE/'CEV.csv')
    boundary = read(WELFARE/'indifference.csv')
    fig,axes = plt.subplots(1,2,figsize=(10.5,6.2),sharey=True,layout='constrained')
    for a,chi in zip(axes,(1.5,7.5)):
        grid = {(r['sigma_inf'],r['B0']):r['CEV_percent'] for r in rows if r['chi']==chi}
        s,b = [np.unique(v) for v in zip(*grid)]
        z = np.array([[grid[i,j] for j in b] for i in s])
        ss = np.linspace(s[0],s[-1],420)
        bb = np.geomspace(b[0],b[-1],420)
        # Interpolate in sigma and log initial efficiency, keeping zero as the color midpoint.
        val = PchipInterpolator(s,z)(ss)
        val = PchipInterpolator(np.log(b),val.T)(np.log(bb))
        norm = mpl.colors.SymLogNorm(linthresh=3,vmin=-140,vmax=140)
        im = a.pcolormesh(ss,bb,val,norm=norm,cmap='RdBu',shading='auto',rasterized=True)
        curve = [(r['sigma_inf'],r['B0_indifference']) for r in boundary if r['chi']==chi]
        if curve[-1][0] < s[-1]:
            edge = brentq(PchipInterpolator(s,z[:,-1]),curve[-1][0],s[-1])
            curve.append((edge,b[-1]))
        a.plot(*zip(*curve),color='black',label='Household indifference')
        a.plot(ss,[M.bad(v) for v in ss],color='black',ls='--',label='Competitive adoption threshold')
        a.scatter([.9,1.5],[B0,B0],facecolors='white',edgecolors='black',zorder=5,clip_on=False)
        a.set_yscale('log')
        a.set_yticks([.5,1,2,5,10,20,50,100,200,500])
        a.yaxis.set_major_formatter(ScalarFormatter())
        a.set(xlim=(s[0],s[-1]),ylim=(b[0],b[-1]),title=rf'Research productivity $\chi={chi}$')
        a.set_xlabel(r'Limiting elasticity $\sigma_\infty$')
    axes[0].set_ylabel(r'Initial AI efficiency $B_0$')
    fig.legend(*axes[0].get_legend_handles_labels(),loc='outside lower center',ncol=2)
    ticks = [-30,-15,-8,-3,0,3,8,15,30,60,140]
    cb = fig.colorbar(im, ax=axes, label='CEV (%)', ticks=ticks)
    cb.set_ticklabels([str(t) for t in ticks])
    save(fig,out,10)


def plot_all(out):
    mpl.rcParams.update({'axes.spines.top':False,'font.size':10,'pdf.fonttype':42})
    transitions(out,.9,7)
    transitions(out,1.5,8)
    sensitivity(out)
    welfare(out)
    subprocess.run([sys.executable,str(WELFARE/'plot_consumption_and_interest.py'),str(out)],check=True)
    print('Figures 7–10 and the archived consumption example plotted.')
    print('For Figure 11, run python replication/immobile_labor/figure.py.')
