"""Reproduce Figure 10 from consumption_and_interest.csv.

The data cover the first 65 years of the welfare simulation with B0 = 100,
sigma_inf = 1.50 and chi = 1.5. The first row is the post-grant allocation.
The net real rate is annual, in percent. The consumption gap is 100 times
the ratio of monopoly to competitive consumption per person, minus 100.
The grid includes the two rate crossings and the two consumption crossings.
Run this file with an optional output directory to save a separate copy.
"""

import argparse
import os
from pathlib import Path

import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.font_manager import FontProperties as FP

base = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output_dir', nargs='?', type=Path,
                    default=base.parents[1] / 'figures_rewrite' / 'welfare_grid')
dest = parser.parse_args().output_dir
dest.mkdir(exist_ok=True, parents=True)
mpl.rcParams.update({'font.family': 'DejaVu Sans', 'mathtext.fontset': 'stix',
                     'font.size': 11, 'pdf.fonttype': 42, 'axes.unicode_minus': True})


def font(filename, size, family, weight='normal'):
    path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / filename
    if path.is_file():
        return FP(fname=str(path), size=size)
    return FP(family=family, weight=weight, size=size)


ser = font('georgiab.ttf', 12.3, 'DejaVu Serif', 'bold')
txt = font('arial.ttf', 11.4, 'DejaVu Sans')
bold = font('arialbd.ttf', 11.3, 'DejaVu Sans', 'bold')
C, ink, S, rust, grey = '#183F65', '#14283A', '#495769', '#A13F1A', '#A1ABB4'

t, r, gap = np.loadtxt(base / 'consumption_and_interest.csv', delimiter=',', skiprows=1).T
t1, t2 = (t[np.argmin(np.abs(r - rate))] for rate in (4, 5))
imin = np.argmin(gap)
h1 = t[np.argmin(abs(gap[:imin]))]
h2 = t[imin + np.argmin(abs(gap[imin:]))]

fig,axs=plt.subplots(1,2,figsize=(10.6,3.86),dpi=150)
fig.subplots_adjust(left=.050,right=.982,top=.849,bottom=.218,wspace=.193)
for ax in axs:
    ax.set_xlim(-.65,65.6)
    ax.set_xticks(range(0,61,10))
    ax.tick_params(colors=S,length=0,pad=5,labelsize=10.3)
    for side in ax.spines.values():side.set_visible(False)
    ax.spines['bottom'].set_visible(True)
    ax.spines['bottom'].set_color('#AEB9C1')
    ax.grid(axis='y',color='#DFE6EA',lw=.72)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x,p:('−' if x<0 else '')+f'{int(abs(x))}%'))
    ax.tick_params(axis='y',pad=4)
    ax.axvline(0,color=grey,lw=.7)
ax,bx=axs
ax.set_title('A.  Net real interest rate',fontproperties=ser,loc='left',pad=12,color=ink)
bx.set_title('B.  Consumption per person relative to competition',fontproperties=ser,loc='left',pad=12,color=ink)
ax.set_ylim(2,6)
ax.set_yticks([2,3,4,5,6])
ax.axhline(5,ls=(0,(2,2.3)),color=S,lw=1.4)
ax.axhline(4,ls=(0,(5,3)),color=rust,lw=1.3)
ax.plot([0,0],[5,r[0]],lw=1.5,color=C,zorder=3)
ax.plot(t,r,lw=2.1,color=C,zorder=3)
ax.scatter(0,5,s=30,facecolors='white',edgecolors=C,lw=1.4,zorder=5)
ax.scatter(0,r[0],s=33,color=C,edgecolors='white',lw=.8,zorder=5)
ax.text(1.9,2.37,f'{r[0]:.1f}%',fontproperties=bold,va='center',color=C)
for ts,val,col in [(t1,4,rust),(t2,5,C)]:
    ax.scatter(ts,val,s=36,facecolors=col,edgecolors='white',lw=.85,zorder=5)
    ax.vlines(ts,2,val,colors=col,alpha=.27,lw=.85,linestyles=(0,(3,2)))
ax.text(t1+1.5,3.64,f'{t1:.1f} years',color=rust,fontproperties=bold)
ax.text(t2-1,5.23,f'{t2:.1f} years',ha='right',color=C,fontproperties=bold)
ax.text(64,4.72,r'Competition ($\rho+\gamma$)',ha='right',color=S,fontproperties=txt)
ax.text(64,4.13,r'Discount rate ($\rho$)',ha='right',color=rust,fontproperties=txt)
bx.set_ylim(-13.8,13.8)
bx.set_yticks([-10,-5,0,5,10])
bx.axhline(0,color=S,lw=1.3,ls=(0,(2,2.3)))
bx.plot([0,0],[0,gap[0]],color=C,lw=1.45,zorder=3)
bx.fill_between(t,0,gap,where=(t>=h1)&(t<=h2),color=rust,alpha=.107)
bx.fill_between(t,0,gap,where=(t<=h1)|(t>=h2),color=C,alpha=.079)
bx.plot(t,gap,color=C,lw=2.1,zorder=3)
bx.scatter(0,0,s=28,facecolors='white',edgecolors=C,lw=1.15,zorder=6)
bx.scatter([0,h1,t2,h2],[gap[0],0,np.interp(t2,t,gap),0],s=36,color=C,edgecolors='white',lw=.9,zorder=5)
bx.text(1.7,10.64,f'{gap[0]:+.1f}%',fontproperties=bold,va='center',color=C)
bx.text(h1+1.3,1.25,f'{h1:.1f} years',fontproperties=txt,color=ink)
bx.text(h2-1,1.25,f'{h2:.1f} years',ha='right',fontproperties=txt,color=ink)
bx.text(24,-4.3,f'{h2 - h1:.0f} years below the\ncompetitive path',fontproperties=bold,ha='center',va='center',color=rust,linespacing=1.15)
bx.text(t2+1.5,-12.3,f'−{abs(gap[imin]):.1f}% at {t2:.1f} years',color=C,fontproperties=bold,va='center')
fig.text(.515,.058,'Years since the monopoly grant',ha='center',fontproperties=txt,color=S)
fig.savefig(dest / 'consumption_and_interest.pdf', facecolor='white', dpi=155,
            metadata={'CreationDate': None})
plt.close(fig)
