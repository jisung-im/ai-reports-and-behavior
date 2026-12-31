"""Regenerate Private-memory.png from CSVs with Matplotlib."""
import csv,statistics as st,sys
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parent
d=Path(sys.argv[1]) if len(sys.argv)>1 else root/'private-results'
def avg(name,col,**query):
    with (d/(name+'.csv')).open(encoding='utf8') as f:
        v=[float(z[col]) for z in csv.DictReader(f) if all(z[k]==value for k,value in query.items())]
    assert len(v)==8
    return st.mean(v)
ink,muted,teal,rust,bg='#142f3b','#485f68','#00685c','#9d421b','#fafbf7'
mpl.rcParams.update({'font.family':['Segoe UI','DejaVu Sans'],'text.color':ink,'figure.facecolor':bg})
fig=plt.figure(figsize=(10.7,7.2),dpi=155)
def label(x,y,s,size=12,color=ink,bold=False,align='left'):
    fig.text(x,y,s,fontsize=size,color=color,fontweight='bold' if bold else 'normal',ha=align)
def block(x,y,w,h,c):
    fig.add_artist(plt.Rectangle((x,y),w,h,facecolor=c,transform=fig.transFigure))
def rule(y):
    block(.05,y,.90,.0016,'#ccd9d5')
label(.05,.926,'Whose mistake does the report predict?',22,ink,True)
label(.05,.874,'Two copies see the same five flashes. Each answer is locked before either two-bit note is sent.',11.8,muted)
rule(.838)
label(.05,.784,'Prediction error after the notes are delivered',15,ink,True)
label(.05,.736,'Lower Brier scores are better. Green marks the original writer in each row.',11.6,muted)
cols=[(.05,'Routing'),(.258,'Report read by'),(.479,'Written by'),(.695,'Predict A’s error'),(.876,'Predict B’s error')]
for i,(x,s) in enumerate(cols):
    label(x,.670,s,11,muted,True,'left' if i==0 else 'center')
for i,(route,holder) in enumerate([('keep','A'),('keep','B'),('exchange','A'),('exchange','B')]):
    y=.607-i*.061-(.014 if i>1 else 0)
    writer=holder if route=='keep' else ('A' if holder=='B' else 'B')
    label(.05,y,'Kept' if route=='keep' else 'Exchanged',11.8)
    label(.258,y,holder,12,ink,False,'center')
    label(.479,y,writer,12,ink,True,'center')
    for j,author in enumerate('AB'):
        x=cols[j+3][0]
        z=avg('exchange','predict_'+author,route=route,holder=holder)
        block(x-.079,y-.013,.158,.050,'#dcefe8' if author==writer else '#edf0ef')
        label(x,y,f'{z:.5f}',12,teal if author==writer else ink,author==writer,'center')
rule(.36)
label(.05,.306,'When only one copy was wrong, could we tell which one?',14.6,ink,True)
label(.05,.257,'The larger forecast points to its author. Ties count half. The dashed line marks 50% chance.',11.4,muted)
for j,(title,z) in enumerate([('Exchanged • one extra impairment',avg('routing','ranking',route='exchange')),
                            ('Both equally impaired',avg('matched','ranking',condition='equal'))]):
    y=.191-.063*j
    label(.05,y,title,11.2)
    block(.43,y-.002,.413,.024,'#e0e8e5')
    block(.43,y-.002,z*.413,.024,teal)
    label(.946,y,f'{z:.1%}',12,teal,True,'right')
fig.add_artist(plt.Line2D([.6365,.6365],[.116,.225],lw=1.7,ls='--',color=ink,transform=fig.transFigure))
label(.05,.048,'Eight training runs   /   524,288 retained pairs   /   524,288 exchanged pairs   /   Answers sealed',10.7,muted)
fig.savefig(root/'Private-memory.png',facecolor=bg)

