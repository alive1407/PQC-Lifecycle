"""Replay from the checkout. Write regenerated figures and tables to build/report."""
from pathlib import Path
import itertools
import check_schedule
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
base=Path(__file__).resolve().parent
root=base.parent
results=root/'build'/'report'
figs=results/'figures'; figs.mkdir(exist_ok=True, parents=True)
ev=root/'evidence'
out=results/'analysis';out.mkdir(exist_ok=True)
records=[check_schedule.check(n,h,e)[0] for n,h,e in
         itertools.product(range(1,9),range(1,9),(False,True))]
pd.DataFrame.from_records(records).to_csv(out/'schedule.csv',index=False)
assert len(records)==128
cap=pd.read_csv(ev/'capacity.csv')
rot=pd.read_csv(ev/'rotations.csv')
def load_blocks(folder,pattern,size):
    fs=sorted(folder.glob(pattern))
    assert len(fs)==30
    allrows=[]
    for i,f in enumerate(fs,1):
        k=pd.read_csv(f)
        assert set(k.block)=={i} and k.order.tolist()==list(range(size))
        allrows.append(k)
    return pd.concat(allrows,ignore_index=True)
def ci(x):
    x=np.asarray(x,dtype=float)
    assert len(x)==30
    r=np.random.default_rng(991).choice(x,(10000,len(x)),replace=True)
    return np.quantile(np.median(r,axis=1),[.025,.975])
test=load_blocks(base/'extra'/'raw','process-*.csv',24)
def audit(d,modes,hs,waits):
    assert sorted(d.block.unique())==list(range(1,31))
    for b,g in d.groupby('block'):
        assert len(g)==len(hs)*len(modes)*len(waits)
        assert set(zip(g['mode'],g.reserve,g.target_ms))==set(itertools.product(modes,hs,waits))
    assert (d.verified==8).all() and (d.requested==8).all()
    assert (d.owners==256-d.reserve).all() and (d.sample_slots<=256).all()
    assert (d.completed.between(0,8)).all() and (d.rejections>=0).all()
    assert (d.total_us>=d.held_us).all()
audit(cap.assign(target_ms=15),['DIRECT','BUDGET','RETRY'],[1,2,4,8],[15])
audit(test,['FIXED','BACKOFF','SERIAL','BUDGET'],[1,4,8],[0,15])
assert (rot[['old_checked','new_checked','policy_denied','stale_denied','exception_released']].to_numpy()==np.array([4,1,1,1,1])).all()
assert len(rot)==500 and (rot.version==rot['round']+1).all()
assert (cap.sample_slots==256).all()
direct=cap[cap["mode"]=="DIRECT"]
assert (direct.completed==direct.reserve).all()
assert (cap[cap["mode"]!="DIRECT"].completed==8).all()
assert (test.completed==8).all()
assert (test[test["mode"].isin(["SERIAL","BUDGET"])].rejections==0).all()
for f in (base/'extra'/'raw').glob('process-*.csv'):
    assert 'native slots = 0' in Path(str(f)+'.status').read_text()
diag=pd.concat([pd.read_csv(ev/'repeat'/f'block-{i:02d}'/'stages.csv') for i in range(1,31)])
assert len(diag)==1260
dx=diag[diag.stage=='T6'].copy()
assert (dx.calls==100).all() and (dx.slots==0).all() and (dx.open==0).all()
assert (dx.submissions==np.where(dx.backend=='BYTES',101,0)).all()
dx['rss_mib']=dx.rss_kib/1024
for r in pd.read_csv(ev/'summary'/'paired_differences.csv').itertuples():
    if r.metric not in ('rss_mib','submitted_bytes'):continue
    y=dx[dx.algorithm==r.algorithm].pivot(index='block',columns='backend',values=r.metric)
    delta=y.HANDLE-y[r.reference]
    assert np.allclose([delta.median(),*ci(delta)],[r.estimate,r.low,r.high])
summary=[]
adjusted=[]
for (wait,h),g in test.groupby(['target_ms','reserve']):
    p=g.pivot(index='block',columns='mode',values='total_us')/1000
    residual=p-g.pivot(index="block",columns="mode",values="held_us")/1000
    contrast=residual.SERIAL-residual.BUDGET
    adjusted.append([wait,h,contrast.median(),*ci(contrast),(contrast>0).sum()])
    for m in ['FIXED','BACKOFF','SERIAL','BUDGET']:
        a=g[g['mode']==m]
        x=p[m]-p.BUDGET
        lo,hi=ci(x)
        summary.append([wait,h,m,a.completed.sum(),a.rejections.sum(),p[m].median(),x.median(),lo,hi,(x>0).sum(),a.held_us.median()/1000])
s=pd.DataFrame(summary,columns='hold h mode completed rej median delta lo hi queue_faster held'.split())
s.to_csv(out/'supplement.csv',index=False)
pd.DataFrame(adjusted,columns=['hold','h','median_after_sample','lo','hi','queue_faster']).to_csv(out/'after_sample.csv',index=False)
print(s.round(4).to_string(index=False))
print(test.groupby('mode')[['completed','rejections']].sum())
print(test.groupby('target_ms').held_us.describe())
pairs=[]
for h,g in cap.groupby('reserve'):
    p=g.pivot(index='block',columns='mode',values='total_us')/1000
    holds=g.pivot(index='block',columns='mode',values='held_us')/1000
    diff=p.RETRY-p.BUDGET
    pairs.append([h,diff.median(),(diff>0).sum(),(diff-holds.RETRY+holds.BUDGET).median()])
pd.DataFrame(pairs,columns=['h','median_delta','queue_faster','median_delta_after_sample']).to_csv(out/'original_differences.csv',index=False)
print(pairs)
rot.groupby('algorithm')[['publication_us','rotation_us']].quantile([.5,.95,.99,1]).to_csv(out/'handoff.csv')
d=load_blocks(ev/'sessions','block-*.csv',96)
assert all(len(r.latency_ns.split())==r.calls for r in d.itertuples())
assert d.calls.sum()==76320
sums=d.pivot_table(index='block',columns='policy',values='total_ns',aggfunc='sum')/1e6
p99=d.groupby(['block','policy']).latency_ns.agg(lambda x: np.quantile(np.fromstring(' '.join(x),sep=' '),.99)/1e6).unstack()
for r in pd.read_csv(root/'panel'/'summary.csv').itertuples():
    ratio=sums[r.policy]/sums.RULE
    assert np.allclose([sums[r.policy].median(),p99[r.policy].median(),ratio.median(),*ci(ratio)],
        [r.median_ms,r.median_p99_ms,r.ratio_to_rule,r.lower,r.upper])
sel=d.pivot(index=['block','algorithm','workers','calls'],columns='policy',values='backend')
x=sel[sel.RULE!=sel.ADAPTIVE].reset_index()
assert len(x)==60 and x.calls.sum()==300 and (sel.RULE==sel.SLOPE).all()
assert (sel.ADAPTIVE=='BYTES').sum()==0
subset=d[(d.algorithm=='SIGN') & (d.workers==1)&(d.calls<=8)]
q=subset.pivot_table(index='block',columns='policy',values='total_ns',aggfunc='sum')
print('two changed cases combined', (q.ADAPTIVE/q.RULE).median(),ci(q.ADAPTIVE/q.RULE))
print('aggregate model faster', (sums.ADAPTIVE<sums.RULE).sum())
mpl.rcParams.update({'font.size':8,'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#546172','axes.linewidth':.6,'xtick.major.size':2.5,'ytick.major.size':2.5,'axes.labelpad':3})
navy='#173149';teal='#006c64';red='#a33b1b';grey='#516373'
def save(f,n):
    f.savefig(figs/(n+'.pdf'),bbox_inches='tight',pad_inches=.026)
    plt.close(f)
f,ax=plt.subplots(figsize=(3.43,1.64))
ax.set(xlim=(-.04,11),ylim=(-.1,4.4))
ax.axis('off')
def note(x,y,t,col=navy,sz=7.6,align='left',weight='normal'):
    ax.text(x,y,t,ha=align,va='center',fontsize=sz,color=col,fontweight=weight)
def bar(x1,x2,y,lab,bg,fg='white'):
    ax.add_patch(Rectangle((x1,y-.265),x2-x1,.53,color=bg,lw=0))
    note((x1+x2)/2,y,lab,fg,7.15,'center')
for x,t in [(4.7,'Publish'),(9.25,'Release')]:
    note(x,4.12,t,navy,7.4,'center','bold')
    ax.plot([x,x],[.5,3.86],ls='--',lw=.8,color=grey,zorder=-1)
note(0,3.37,'Version v')
note(0,2.52,'Version v+1')
note(0,1.67,'Late v call')
note(0,.82,'Permit')
bar(2.56,4.7,3.37,'Admit',navy);bar(4.7,9.25,3.37,'Finish old calls','#dbe4eb',navy)
bar(3.02,4.7,2.52,'Open','#cde7e0',teal);bar(4.7,10.98,2.52,'Accept new calls',teal)
note(5.0,1.67,'×  Reject stale version',red,7.5,'left','bold')
bar(2.56,9.25,.82,'Held until old key closes','#dcece7',navy)
ax.annotate('',(10.98,.25),(2.5,.25),arrowprops={'arrowstyle':'->','lw':.8,'color':navy})
note(0,.23,'Time')
save(f,'handoff')
# Original rejection counts, descriptive pressure series.
f,ax=plt.subplots(figsize=(3.36,1.78))
for k,m in enumerate([1,2,4,8]):
    vals=cap[(cap.reserve==m)&(cap['mode']=='RETRY')].rejections.to_numpy()
    offsets=np.linspace(-.17,.17,len(vals))
    ax.scatter(k+offsets,vals,s=10,color=teal,alpha=.48,edgecolor='none')
    med=np.median(vals)
    ax.hlines(med,k-.23,k+.23,color=navy,lw=1.7)
    ax.text(k, max(vals)+6,str(int(med)),ha='center',fontsize=8,fontweight='bold',color=navy)
ax.set(xticks=range(4),xticklabels=['1','2','4','8'],ylim=(-6,119),yticks=[0,25,50,75,100],xlabel='Free slots before replacement',ylabel='Rejections per burst')
ax.grid(axis='y',lw=.5,color='#d9e0e4');ax.set_axisbelow(True)
save(f,'bursts')
# Paired wall times. Exact complementary comparisons with no forced sleep.
f,axes=plt.subplots(1,2,figsize=(6.96,2.5),gridspec_kw={'wspace':.12})
for ax,hold in zip(axes,[0,15]):
    for y,h in zip([2,1,0],[1,4,8]):
        for m,offset,col,mark,lab in [('FIXED',.245,navy,'s','Fixed retry'),('BACKOFF',0,red,'^','Randomized retry'),('SERIAL',-.245,teal,'o','Serial queue')]:
            z=s[(s['mode']==m)&(s.h==h)&(s.hold==hold)].iloc[0]
            ax.errorbar(z.delta,y+offset,xerr=np.array([[z.delta-z.lo],[z.hi-z.delta]]),color=col,capsize=2,marker=mark,markersize=4,lw=1.15,label=lab if not y else None)
    ax.set(xlim=(-1.1,6.65),ylim=(-.54,2.54),yticks=[0,1,2],yticklabels=['8 free','4 free','1 free'] if hold==0 else [],xticks=range(-1,7))
    ax.set_title('(a) No added sleep' if hold==0 else '(b) 15 ms target hold',fontweight='bold',fontsize=8.5,pad=6)
    ax.axvline(0,c='#546172',ls='--',lw=.9)
    ax.grid(axis='x',color='#d6dce0',lw=.4);ax.set_axisbelow(True)
    for yy in [.5,1.5]:ax.axhline(yy,c='#d6dce0',lw=.45)
    ax.tick_params(axis='y',length=0)
f.text(.51,-.065,'Median paired difference in burst time (comparator minus reserved queue), ms',ha='center',fontsize=8)
f.legend(*axes[0].get_legend_handles_labels(),loc='lower center',bbox_to_anchor=(.52,-.24),ncol=3,frameon=False,fontsize=8.3)
save(f,'paired')
# How much does the selector differ from a fixed per-algorithm rule?
f,ax=plt.subplots(figsize=(3.41,1.48))
ax.set(xticks=range(4),xticklabels=['2','8','32','64'],yticks=range(4),yticklabels=['KEM, 1 task','KEM, 4 tasks','DSA, 1 task','DSA, 4 tasks'],xlim=(-.5,3.5),ylim=(3.5,-.5),xlabel='Declared calls per session')
ax.tick_params(axis='both',length=0)
for sp in ax.spines.values():sp.set_visible(False)
for i,(a,w) in enumerate(itertools.product(['KEM','SIGN'],[1,4])):
    for j,n in enumerate([2,8,32,64]):
        v=sel.loc[(1,a,w,n)]
        diff=v.ADAPTIVE!=v.RULE
        ax.add_patch(Rectangle((j-.488,i-.475),.976,.95,color=red if diff else '#dce6e9',lw=0))
        txt='Java' if v.ADAPTIVE=='MANAGED' else 'Handle'
        ax.text(j,i,txt+('*' if diff else ''),ha='center',va='center',color='white' if diff else navy,fontsize=7.5)
save(f,'choices')

for ref in sorted((base/'analysis').glob('*.csv')):
    pd.testing.assert_frame_equal(pd.read_csv(ref),pd.read_csv(out/ref.name),rtol=1e-9,atol=1e-10)
print('Matched all recorded comparison tables. Regenerated figures and tables under build/report.')
