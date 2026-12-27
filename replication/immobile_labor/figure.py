"""Solve the two-activity transition, compare trajectories, and plot Figure 10."""
from pathlib import Path
import numpy as np
from model import check, gam, rootdate, Bmax, h, d, a, rho
root=Path(__file__).resolve().parent
out=root.parent/'output'/'immobile_labor'
out.mkdir(exist_ok=True,parents=True)
p=check()
ts=np.r_[np.arange(0,2200,10),np.arange(2200,150000,50),150000]/1000.
series=p.path(ts)
source=np.c_[ts,np.log(series['K']),series['interest']]
np.savetxt(out/'environment.csv',source,header='time,log_k,r',comments='',delimiter=',',fmt=['%.3f','%.13f','%.13f'])
assert np.max(np.abs(np.loadtxt(root/'environment.csv',delimiter=',',skiprows=1)-source))<1e-8
extra=p.path(np.array([150.,180.,200.,220.,250.,300.,400.]))
assert np.all((np.diff(np.log(extra['K']))/np.diff(extra['t']))>0.018)
assert np.all((np.diff(np.log(extra['K']))/np.diff(extra['t']))<np.array([.052]*5+[.030]))
for i,(l,r) in enumerate([(.090,.096),(.087,.092),(.084,.088),(.080,.085),(.077,.081),(.070,.079)]):
    assert np.all((l<=extra['interest'][i:i+2]) & (extra['interest'][i:i+2]<=r))
rr=a*((1-a)**2*Bmax*.001)**((1-a)/a)-d
assert .070<rr<.079 and .018<rr-rho-gam<.030
# Independent accounting checks on the solved path.
times=np.unique(np.r_[np.linspace(0.,650.,26001),p.A,p.B-1.e-8,p.B+1.e-8])
z=p.path(times)
assert np.all(z['dD']>0.)
K=z['K']
Y=z['Y']
payment=(z['C']+z['S'])/2+z['price']*z['x']+(z['interest']+d)*K
spend=z['cons']+z['Research']+z['x']/z['B']+(d+h+z['growthK'])*K
assert np.max(abs(payment/Y-1))<1.e-10 and np.max(abs(spend/Y-1))<1.e-10
assert np.max(abs((z['price']*z['B']*(1-z['e'])-1)[times>p.A+1e-8]))<1.e-9
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from matplotlib.lines import Line2D
import csv
from matplotlib import rcParams
rcParams.update({'font.family':'DejaVu Serif','mathtext.fontset':'dejavuserif','font.size':11.8,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.axisbelow':True})
C='#006B64';S='#AB4225';ink='#172F47';grid='#D7DEDE';label='#374B54'
fig,axs=plt.subplots(1,2,figsize=(12.0,5.08))
fig.subplots_adjust(left=.066,right=.983,top=.744,bottom=.139,wspace=.212)
def style(ax,xticks,yticks,title):
    ax.set_title(title,loc='left',fontsize=13.45,pad=14.5,color=ink,weight='bold')
    ax.set_xticks(xticks)
    ax.set_yticks(yticks)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda t,pos:f'{t:g}%'.replace('-','−')))
    ax.grid(axis='y',color=grid,linewidth=.72)
    ax.axhline(0,color=label,lw=.91)
    ax.spines['left'].set_visible(False);ax.spines['bottom'].set_color(grid)
    ax.tick_params(colors=label,length=0,pad=5,labelsize=11.2)
    ax.set_xlabel('Years since the monopoly grant',labelpad=8.5,color=label,fontsize=11.5)
a0,a1=axs
style(a0,range(1,11),range(-2,5),'A    Annual wage growth')
a0.set(xlim=(.82,10.18),ylim=(-2.15,4.04))
style(a1,[0,4,8,12,16,20],range(0,51,10),'B    Wages relative to competition')
a1.set(xlim=(0,20.12),ylim=(-5.3,50.2))
years=np.arange(0,21)
y=p.path(years)
annual={k:100*(gam+np.diff(np.log(y[k]))) for k in ['C','S']}
c=annual['C'];s=annual['S']
assert np.all(c[:5]>s[:5]) and np.all(c[5:]<s[5:])
t=np.unique(np.r_[np.linspace(0,20,2000),p.A,p.B-1e-7,p.B+1.e-7,p.E])
v=p.path(t)
a0.plot(years[1:11],c[:10],color=C,lw=2.55,marker='o',ms=5.4)
a0.plot(years[1:11],s[:10],color=S,lw=2.55,ls=(0,(4,2)),marker='s',ms=5.2)
a0.axvspan(5,6,facecolor=ink,alpha=.052,lw=0)
a0.annotate('Growth in S first exceeds\ngrowth in C in year 6',xy=(6,2.53),xytext=(5.15,.72),va='center',ha='left',fontsize=10.55,color=ink,arrowprops=dict(arrowstyle='-',color=label,lw=1))
a1.plot(t,100*(v['cmpC']-1),color=C,lw=2.55)
a1.plot(t,100*(v['cmpS']-1),color=S,lw=2.55,ls=(0,(4,2)))
cr=rootdate(p)
cy=100*(p.path(cr)['cmpS']-1)
a1.scatter([cr],[cy],s=44,zorder=8,color=ink)
a1.annotate('Same percentage gain\nafter 13.7 years',xy=(cr,cy),xytext=(2.0,35.2),va='center',fontsize=10.9,color=ink,arrowprops=dict(arrowstyle='-',color=label,lw=1.0))
fig.legend(handles=[Line2D([0],[0],color=C,lw=2.7,label='C   Some tasks require human labor'),Line2D([0],[0],color=S,ls=(0,(4,2)),lw=2.7,label='S   AI can perform every task')],loc='upper center',bbox_to_anchor=(.52,1.001),frameon=False,ncol=2,columnspacing=3.9,handletextpad=.7,handlelength=2.7,fontsize=12.05)
for typ in ['png','pdf']:
 fig.savefig(out/('wage-transition.'+typ),facecolor='white',dpi=188)
plt.close(fig)
with (out/'annual.csv').open('w',encoding='utf-8',newline='') as f:
 wr=csv.writer(f);wr.writerow(['Year','log_growth_C_pct','log_growth_S_pct','diff_from_competitive_C_pct','diff_from_competitive_S_pct','wageS_div_wageC'])
 for i in range(1,21):wr.writerow([i,c[i-1],s[i-1],100*(y['cmpC'][i]-1),100*(y['cmpS'][i]-1),y['rel'][i]])
print(f"Growth reversal at {p.E:.1f} years, relative gains cross at {cr:.1f} years ({cy:.2f}%).")
