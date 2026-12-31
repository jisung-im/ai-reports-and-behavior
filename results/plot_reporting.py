"""Draw the report figure from the verified CSVs. Matplotlib only."""
from pathlib import Path
import statistics as st
import csv,sys
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parent
d=Path(sys.argv[1]) if len(sys.argv)>1 else root/'reporting-results'


def mean(name,field,**filters):
    with (d/(name+'.csv')).open(encoding='utf8') as f:
        x=[float(r[field]) for r in csv.DictReader(f) if all(r[k]==str(z) for k,z in filters.items())]
    assert len(x)==5
    return st.mean(x)


ink,sub,green,clay,bg,track='#11303a','#475e66','#006a60','#a34318','#fbfcf9','#e5ebe8'
mpl.rcParams.update({'font.family':['Segoe UI','DejaVu Sans'],'text.color':ink,
                     'axes.facecolor':bg,'figure.facecolor':bg})
fig=plt.figure(figsize=(10.8,7.0),dpi=145)


def label(x,y,s,size=12,col=ink,bold=False,align='left'):
    fig.text(x,y,s,fontsize=size,color=col,fontweight='bold' if bold else 'normal',ha=align)


def rect(x,y,w,h,c):
    fig.add_artist(plt.Rectangle((x,y),w,h,facecolor=c,transform=fig.transFigure))


def rule(y):
    rect(.045,y,.91,.0016,'#ccd8d6')


label(.045,.926,'What does a two-bit message preserve?',22,ink,True)
label(.045,.873,'The writer chose one of four symbols before it knew which clue, if any, would arrive.',12,sub)
rule(.836)
label(.045,.781,'Reader’s estimate that the original answer is correct',14.3,ink,True)
cols=[(.378,'Frequency','freq'),(.537,'No clue','none'),(.716,'A disagrees','A_no'),(.887,'B disagrees','B_no')]
label(.045,.707,'Inferred meaning',11,sub,True)
for x,s,_ in cols:label(x,.707,s,11,sub,True,'center')
for i,(role,title) in enumerate([('strong','Strong initial answer'),('cautious','Treat both cautiously'),
                          ('trust_A','Give more weight to A'),('trust_B','Give more weight to B')]):
    y=.635-.071*i
    label(.045,y,title,11.8)
    for x,_,k in cols:
        z=mean('meanings',k,role=role)
        emph=k!='freq'
        col=ink
        if emph:
            col=green if z>.71 else clay if z<.3 else ink
            rect(x-.072,y-.012,.144,.052,('#dcefe9' if z>.71 else '#fae4d8' if z<.3 else '#eef1ef'))
        label(x,y,f'{z:.1%}',12.5,col,emph,'center')
rule(.375)
label(.045,.32,'What if the writer learns that only source A can appear later?',14.2,ink,True)
label(.045,.269,'Share of variation in each source’s estimated reliability explained by the message',11,sub)
for i,(code,title) in enumerate([('free2','Either source possible'),('only_A','Only A possible')]):
    y=.196-.068*i
    label(.045,y,title,11.5)
    for x,k,c in [(.313,'A',green),(.655,'B',clay)]:
        z=mean('information',k,code=code)
        label(x,y,k,11,c,True)
        rect(x+.024,y-.001,.181,.021,track)
        rect(x+.024,y-.001,.181*z,.021,c)
        label(x+.222,y,f'{z:.1%}' if z>=.001 else '<0.1%',11.3,c,True)
label(.045,.048,'Five training runs   /   81,920 test histories   /   Symbol names assigned after training',10.8,sub)
fig.savefig(root/'Reporting.png',facecolor=bg)
