"""Create the report ownership figure from the saved scores."""
import csv,sys,statistics as st
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parent
d=Path(sys.argv[1]) if len(sys.argv)>1 else root/'ownership-results'
def read(name):
    with (d/(name+'.csv')).open(encoding='utf8') as f:
        return [r for r in csv.DictReader(f) if r['regime']=='equal']
rows=read('accuracy')
conflicts=read('conflict')
methods=['utility','association','similarity']
def values(m,case):
    if case in ['own_also_better','own_when_worse']:
        v=[float(r[case]) for r in conflicts if r['method']==m]
    else:
        v=[float(r['accuracy']) for r in rows if r['method']==m and r['variant']==case]
    assert len(v)==8
    return [100*t for t in v]
ink,muted,teal,rust,slate,bg='#142f3b','#405e67','#00685c','#aa4318','#545684','#fafbf7'
colors=[rust,teal,slate]
mpl.rcParams.update({'font.family':['Segoe UI','DejaVu Sans'],'text.color':ink,'figure.facecolor':bg})
fig=plt.figure(figsize=(10,8),dpi=150)
def text(x,y,s,size=12,color=ink,bold=False,align='left'):
    fig.text(x,y,s,fontsize=size,color=color,fontweight='bold' if bold else 'normal',ha=align)
def block(x,y,w,h,c):
    fig.add_artist(plt.Rectangle((x,y),w,h,facecolor=c,transform=fig.transFigure))
text(.045,.933,'Which note did I write?',23,ink,True)
text(.045,.888,'How often each copy picked its own report when two different notes were shown',12.8,muted)
for i,(s,x) in enumerate([('Mistake forecasting',.046),('Unlabeled co-occurrence',.343),('Simple similarity rule',.693)]):
    block(x,.825,.014,.017,colors[i])
    text(x+.024,.824,s,11.6,colors[i],True)
def panel(bottom,height,cases,labels):
    ax=fig.add_axes([.273,bottom,.671,height],facecolor=bg)
    ax.set_ylim(len(cases)-.5,-.5)
    ax.set_xlim(19,99)
    ax.spines[:].set_visible(False)
    ax.set_yticks(range(len(cases)),labels,color=ink,fontsize=11.7)
    ax.set_xticks([20,35,50,65,80,95],['20%','35%','50%','65%','80%','95%'],color=muted,fontsize=10)
    ax.tick_params(axis='both',length=0,pad=9)
    ax.grid(axis='x',color='#dbe2df',lw=.8)
    ax.axvline(50,ls=(0,(3,2)),color='#56757c',lw=1.35)
    for j,case in enumerate(cases):
        if j:ax.axhline(j-.5,color='#dbe2df',lw=.8)
        for i,m in enumerate(methods):
            v=values(m,case)
            avg=st.mean(v)
            y=j+(i-1)*.255
            ax.plot([min(v),max(v)],[y,y],lw=2,color=colors[i],zorder=4)
            ax.scatter(avg,y,s=43,color=colors[i],zorder=5)
            ax.text(max(v)+1.2,y,f'{avg:.1f}%',color=colors[i],fontsize=10.5,va='center',fontweight='bold')
text(.045,.764,'Whose memory survives?',15,ink,True)
text(.045,.724,'The notes stay fixed. Giving each copy the other’s memory reverses its preference.',11.6,muted)
panel(.435,.263,['retained','exchange','fresh'],['Own memory','Other copy’s memory','Unrelated memory'])
block(.045,.361,.91,.0014,'#c6d3d0')
text(.045,.309,'What if the other note gives a better forecast?',15,ink,True)
text(.045,.270,'Both copies gave the same answer. One note predicts the risk of error better for both.',11.6,muted)
panel(.085,.166,['own_also_better','own_when_worse'],['Own note is better','Own note is worse'])
text(.045,.010,'Dots show eight-run means. Short bars span the runs. Chance is 50%. Both copies had equally noisy memories.',10.25,muted)
fig.savefig(root/'Ownership.png',bbox_inches='tight',pad_inches=.24)

