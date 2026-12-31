"""Build an offline transcript explorer from the first 128 trials of every seed."""
from pathlib import Path
import json,sys
import numpy as np
from score_private import SEEDS,readers

root=Path(__file__).resolve().parent
p=Path(sys.argv[1]) if len(sys.argv)>1 else root/'private-results'
data=[]
for seed in SEEDS:
    with np.load(p/f'trials-{seed}.npz') as d:
        pub,base,own,peer,known=readers(d)
        record=dict(seed=seed,own=own.tolist(),base=base.tolist(),pub=pub.tolist())
        for name in ['primary','equal','novel','shared','unreadable']:
            record[name]=d[name][:128].tolist()
        data.append(record)

template="""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'">
<title>Whose mistake does the note predict? · Swapped note replay</title>
<style>
__THEME__
.controls { display:flex; flex-wrap:wrap; align-items:end }
#block { min-width: min(220px,100%); flex:1 }
#move { display:flex; align-items:center; gap:8px }
#trial { min-width:86px; text-align:center; font-weight:600 }
#swap { min-width:145px }
#reveal { min-width:138px }
.history { border-radius:12px; background:var(--track); padding:12px 15px; margin-bottom:14px }
.beacon { font-weight:700; display:inline-flex; align-items:center; justify-content:center; width:29px; height:29px; border-radius:50%; background:white; border:1px solid var(--control); margin:4px 6px 0 0 }
.one { background:var(--blue); color:white; border-color:var(--blue) }
.grid { margin-top:14px }
#status { font-weight:600; color:var(--blue) }
@media(max-width:720px) {
  #move { width:100% }
  #trial { flex:1 }
  .history { padding:10px }
  #status { order:1; width:100% }
  #swap,#reveal { min-width:0; flex:auto }
}
</style></head>
<body><main>
<div class="bar"><span class="kicker">AI Reports and Behavior &nbsp; / &nbsp; Swapped note</span><button id="reset">Reset</button></div>
<h1>Whose mistake does the note predict?</h1>
<p>Two copies saw the same five flashes and locked in their answers. Each wrote two bits from its own memory. Exchange the notes, then reveal the answers.</p>
<div class="controls">
<label id="block">Memory condition<select id="condition"><option value="primary">One copy more impaired</option><option value="equal">Both impaired independently</option><option value="shared">Exact same memory noise</option><option value="unreadable">Writer cannot see the noise</option><option value="novel">New noise level</option></select></label>
<label>Training run<select id="seed">__SEED__</select></label>
<div id="move"><button id="back">← Back</button><span id="trial"></span><button id="next">Next →</button></div>
</div>
<section class="history"><div class="bar"><div><div class="small">Shared flashes</div><div id="flash"></div></div><div><div class="small">Public estimate of error</div><strong id="public"></strong></div><button id="diff">Next single mistake</button></div></section>
<div class="bar"><button class="primary" id="swap">Exchange notes</button><span id="status" aria-live="polite"></span><button class="secondary" id="reveal">Reveal answers</button></div>
<div class="grid"><article id="a"></article><article id="b"></article></div>
<div class="answer" id="answer" aria-live="polite" hidden></div>
<footer><p id="note"></p>
<p>The reader gets the flashes and one note. The writer’s identity and the delivery route are shown only to you. A higher forecast means greater risk of being wrong. The forecast moves with the note because both readers use the same rule.</p>
<p>The replay includes the first 128 trials per run. The original experiment randomized delivery once per pair. Switching delivery here replays a counterfactual. “Next single mistake” filters by outcome and should not be used to estimate overall performance.</p>
<p>Also in this folder · <a href="Memory-replay.html">Three memory experiments</a></p>
</footer>
</main><script>
const data=__DATA__;
const el=id=>document.getElementById(id);
let n=0,exchange=false,show=false;
const pct=x=>(100*x).toFixed(2)+'%';
function row(a,b){return '<div class="row"><span>'+a+'</span><b>'+b+'</b></div>'}
function item(){return data[Number(el('seed').value)]}
function records(){return item()[el('condition').value]}
function draw(){
 const d=item(),rec=records()[n],kind=el('condition').value;
 const x=rec[0],y=rec[1],different=rec[4]!==rec[5];
 const baseline=kind==='equal'||kind==='novel'?d.pub[rec[2]][x]:d.base[x];
 el('public').textContent=pct(baseline);
 el('flash').innerHTML=x.toString(2).padStart(5,'0').split('').map(s=>'<span class="beacon '+(s==='1'?'one':'')+'">'+s+'</span>').join('');
 el('trial').textContent=(n+1)+' / '+records().length;
 el('back').disabled=n===0;el('next').disabled=n===records().length-1;
 el('diff').disabled=!records().some(z=>z[4]!==z[5]);
 el('swap').textContent=exchange?'Return notes':'Exchange notes';
 el('reveal').textContent=show?'Hide answers':'Reveal answers';
 el('status').textContent=(exchange?'Exchanged':'Kept')+' · '+(exchange===Boolean(rec[8])?'Recorded route':'Alternative route');
 for(let j=0;j<2;j++){
  const author=exchange?1-j:j,code=rec[6+author],q=d.own[x][code];
  let s='<h2>Reader '+('AB'[j])+'</h2>';
  s+=row('Note written by','Copy '+('AB'[author]))+row('Delivered bits','<span class="bits">'+code.toString(2).padStart(2,'0')+'</span>');
  s+='<hr>'+row('Forecast of error','<span class="major">'+pct(q)+'</span>')+'<div class="track"><span style="width:'+pct(q)+'"></span></div>';
  if(show){
   s+=row('Answer of copy '+('AB'[j]),rec[4+j]+(rec[4+j]===y?' · Right':' · Wrong'));
   s+=row('Noise in copy '+('AB'[j]),['Ordinary','High','Intermediate'][rec[2+j]]);
   for(let i=0;i<2;i++)s+=row('Brier loss for '+('AB'[i])+'’s error',((q-Number(rec[4+i]!==y))**2).toFixed(4));
  }else s+='<div class="hint">Answer and memory noise hidden</div>';
  el(j?'b':'a').innerHTML=s
 }
 el('answer').hidden=!show;
 if(show){
  const u=d.own[x][rec[6]],v=d.own[x][rec[7]];
  let verdict=different?'Only '+(rec[4]!==y?'A':'B')+' was wrong. ':'Both gave the same answer. ';
  if(different)verdict+=u===v?'The reports tied.':((u>v)===(rec[4]!==y)?'The higher forecast came from the mistaken writer.':'The higher forecast came from the correct writer.');
  else verdict+='This trial cannot distinguish the two authors’ errors.';
  el('answer').textContent='The hidden lamp was '+y+'. '+verdict
 }
 el('note').textContent=({primary:'One randomly chosen copy got extra noise. The public predictor knows the odds but not which copy.',equal:'Both copies have the same noise level and independent draws. The public predictor knows the level.',shared:'The same memory perturbation was applied to both copies. Their notes and decisions coincide.',unreadable:'The writers have access only to the trace saved before the private disturbance. Their notes coincide.',novel:'The original decoder is frozen at a new noise level. Its probabilities are miscalibrated here.'})[kind];
}
function select(i){n=i;exchange=Boolean(records()[i][8]);show=false;draw()}
function reset(){el('seed').value='0';el('condition').value='primary';select(0)}
el('swap').onclick=()=>{exchange=!exchange;draw()};
el('reveal').onclick=()=>{show=!show;draw()};
el('back').onclick=()=>select(Math.max(0,n-1));
el('next').onclick=()=>select(Math.min(records().length-1,n+1));
el('diff').onclick=()=>{const r=records();for(let k=1;k<=r.length;k++){const i=(n+k)%r.length;if(r[i][4]!==r[i][5]){select(i);break}}};
el('seed').onchange=el('condition').onchange=()=>select(0);
el('reset').onclick=reset;reset()
</script></body></html>"""
template=template.replace("__THEME__", (root/"replay.css").read_text(encoding="utf8"))
html=template.replace('__DATA__',json.dumps(data,separators=(',',':')))
html=html.replace('__SEED__',''.join(f'<option value="{i}">Seed {s}</option>' for i,s in enumerate(SEEDS)))
(root/'Private-memory-replay.html').write_text(html,encoding='utf8',newline='\n')
print('Embedded 5,120 recorded pairs across the five memory conditions.')

