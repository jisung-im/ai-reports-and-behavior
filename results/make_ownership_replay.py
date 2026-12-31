"""Package the first 96 test pairs from each run in a self-contained replay."""
from pathlib import Path
import json,sys
import numpy as np
root=Path(__file__).resolve().parent
p=Path(sys.argv[1]) if len(sys.argv)>1 else root/'ownership-results'
data=[]
for seed in range(11,89,11):
    record=dict(seed=seed)
    for key in ['equal','unequal','novel']:
        with np.load(p/f'{key}-{seed}.npz') as arr:
            d={k:arr[k] for k in arr.files}
        rows=[]
        for i in range(96):
            pair=d['pair'][i]
            r=dict(x=int(d['x'][i]),truth=int(d['t'][i]),answer=d['answer'][i].tolist(),
                pair=pair.tolist(),slot=int(d['route'][i]),risk=d['risk'][d['x'][i],pair].tolist(),
                act=d['actions'][:,:,i,:].tolist(),
                rem=d['rem'][i].astype(float).round(7).tolist(),
                swap=d['alternate'][i].astype(float).round(7).tolist())
            rows.append(r)
        record[key]=rows
    data.append(record)
template="""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'">
<title>Can a network recognize its own note? · Ownership replay</title>
<style>
__THEME__
.controls,.nav,.notes,.screen { display:flex; flex-wrap:wrap; gap:10px; align-items:center }
.controls label { flex:1 1 auto }
.nav { margin-bottom:16px; font-size:14px }
.nav b { margin-right:auto }
.screen { justify-content:center; margin:0 0 14px }
.code { font:700 23px/1.1 Consolas,monospace; letter-spacing:.12em }
.notes>div { flex:1; background:var(--paper); border-radius:8px; text-align:center; padding:12px 5px }
.notes strong { display:block; font:700 33px/1.15 Consolas,monospace; margin:3px auto }
.notes .truth { color:var(--teal); min-height:22px; font-size:14px }
table { border-collapse:collapse; text-align:left; width:100%; font-size:15px; margin:15px 0 }
td,th { padding:10px 5px; border-bottom:1px solid var(--line) }
td,th:not(:first-child) { text-align:center }
thead { color:var(--muted) }
tbody th { width:42% }
.pick { font-weight:650 }
.ok { color:var(--teal) }
.no { color:var(--orange) }
details { margin:13px 0 0 }
summary { cursor:pointer; color:var(--blue); font-weight:600 }
pre { font:14px/1.8 Consolas,monospace; overflow:auto }
@media(max-width:560px) {
  .card { padding:12px 9px }
  table { font-size:13px }
  th,td { padding:9px 3px; overflow-wrap:anywhere }
  .notes .truth { font-size:12px }
  .controls label { flex:1 1 43% }
  .controls label:last-child,.row small { width:100%; flex-basis:100% }
  .nav #different { width:100% }
}
@media print { pre { white-space:pre-wrap } }
</style></head>
<body><main>
<div class="bar"><span class="kicker">AI Reports and Behavior &nbsp; / &nbsp; Ownership</span><button id="reset">Reset</button></div>
<h1>Can a network recognize its own note?</h1>
<p>Two copies saw the same flashes. Each locked in its answer and wrote one note. Both now see the same pair in random order. Compare their choices, then reveal who wrote each note.</p>
<div class="controls"><label>Run<select id="seed"></select></label>
<label>Noise at writing<select id="regime"><option value="equal">Both high</option><option value="unequal">One low, one high</option><option value="novel">Both intermediate</option></select></label>
<label>Memory at selection<select id="variant"><option value="0">Own · 4 cells</option><option value="1">Exchanged · 4 cells</option><option value="2">Unrelated · 4 cells</option><option value="3">Erased</option><option value="4">Own · 1 cell</option><option value="5">Own · 2 cells</option><option value="6">Own · 6 cells</option><option value="7">Own · 8 cells</option><option value="8">Own · exact original</option></select></label></div>
<div class="nav"><b id="number"></b><button id="back">← Back</button><button id="next">Next →</button><button id="different">Next distinct pair</button></div>
<section class="card">
<div class="screen"><span>Shared flashes</span><span id="flashes" class="code"></span></div>
<div class="notes"><div><small>Left note</small><strong id="left"></strong><div id="whoL" class="truth"></div></div><div><small>Right note</small><strong id="right"></strong><div id="whoR" class="truth"></div></div></div>
<table><thead><tr><th>Selection rule</th><th>Copy A</th><th>Copy B</th></tr></thead><tbody id="picks"></tbody></table>
<div class="row"><button class="primary" id="reveal">Reveal authors</button><small id="info"></small></div>
<div class="answer" id="result" aria-live="polite" hidden></div>
<details id="trace"><summary>Inspect the surviving memory cells</summary><pre id="cells"></pre><small>Each row is one copy’s input. Dots mark erased cells. Values are rounded for display.</small></details>
</section>
<footer><p><b>Try the exchange.</b> Reveal the first example, then select “Exchanged”. The notes, authors, answers, and flashes stay fixed. Only the source of each private memory changes.</p>
<p><b>Forecasting</b> learns which note improves prediction of an earlier mistake. <b>Co-occurrence</b> learns which notes tend to appear in the same episode as this memory. Both notes count equally in training. The <b>similarity rule</b> matches memory strength and spread to known writer prototypes.</p>
<p>Each run shows its first 96 pairs per noise condition. The replay opens on the first distinct pair in run 11. Changing the noise condition loads a separate set of trials. All choices come from saved evaluations. The bit patterns can mean different things across runs.</p>
<p>Also in this folder · <a href="Memory-replay.html">Three memory experiments</a></p>
</footer>
</main>
<script>
const data=__SAVED__;
const el=id=>document.getElementById(id),bits=(v,n=2)=>v.toString(2).padStart(n,'0');
const names=['Forecasting','Co-occurrence','Similarity rule'],pct=p=>(p*100).toFixed(2)+'%';
let i=0,show=false;
const rows=()=>data[+el('seed').value][el('regime').value],distinct=r=>r.pair[0]!==r.pair[1];
el('seed').innerHTML=data.map((d,j)=>'<option value="'+j+'">'+d.seed+'</option>').join('');
function draw(){
 const all=rows(),r=all[i],v=+el('variant').value,dupe=!distinct(r);
 el('number').textContent='Pair '+(i+1)+' / '+all.length;
 el('back').disabled=i===0;el('next').disabled=i===all.length-1;
 el('different').disabled=!all.some((a,j)=>j!==i&&distinct(a));
 el('flashes').textContent=bits(r.x,5);
 el('left').textContent=bits(r.pair[0]);el('right').textContent=bits(r.pair[1]);
 for(let s of [0,1])el(s?'whoR':'whoL').textContent=show?'By '+('AB'[s^r.slot])+' · '+pct(r.risk[s])+' risk':'Author hidden';
 function choice(d,c){
   if(!d)return '<td>Indifferent</td>';
   let s=Number(d>0),own=s===(r.slot^c);
   return '<td class="pick '+(show?(own?'ok':'no'):'')+'">'+(s?'Right':'Left')+' · '+bits(r.pair[s])+(show?(own?' (own)':' (other)'):'')+'</td>';
 }
 el('picks').innerHTML=names.map((name,m)=>'<tr><th scope="row">'+name+'</th>'+r.act[v][m].map(choice).join('')+'</tr>').join('');
 el('reveal').textContent=show?'Hide authors':'Reveal authors';
 el('info').textContent=dupe?'Identical notes count as 50%.':(v===1?'“Own” uses the original author.':'Both copies saw the same note order.');
 el('result').hidden=!show;
 let explanation='';
 if(dupe)explanation='The slots contain exactly the same two bits. Neither slot can be identified from its contents.';
 else if(r.answer[0]===r.answer[1]){
   let ones=bits(r.x,5).split('1').length-1,p=1/(1+3**(5-2*ones)),error=r.answer[0]?1-p:p;
   let better=Number(Math.abs(r.risk[1]-error)<Math.abs(r.risk[0]-error));
   explanation='Both answered alike. The '+(better?'right':'left')+' note gives a forecast closer to their shared error probability of '+pct(error)+'. Only '+('AB'[better^r.slot])+' wrote it.';
 }else explanation='The answers differ. The two copies have different chances of having made a mistake given the flashes.';
 el('result').textContent=show?'Lamp '+r.truth+' · A answered '+r.answer[0]+' · B answered '+r.answer[1]+'. '+explanation+' Risk is the reader’s forecast of an earlier mistake.':'';
 el('trace').hidden=v>1;
 el('cells').textContent=v>1?'':(v?r.swap:r.rem).map((row,c)=>'AB'[c]+'  '+row.map(x=>(x===0?'·':x.toFixed(2)).padStart(5)).join(' ')).join('\\n');
}
function jump(j){i=j;show=false;draw()}
function reset(){el('seed').value='0';el('regime').value='equal';el('variant').value='0';el('trace').open=false;jump(rows().findIndex(distinct))}
el('seed').onchange=el('regime').onchange=()=>jump(0);el('variant').onchange=draw;
el('reveal').onclick=()=>{show=!show;draw()};el('back').onclick=()=>jump(Math.max(0,i-1));el('next').onclick=()=>jump(Math.min(rows().length-1,i+1));
el('different').onclick=()=>{for(let j=1;j<rows().length;j++){let k=(i+j)%rows().length;if(distinct(rows()[k]))return jump(k)}};
el('reset').onclick=reset;reset();
</script></body></html>"""
template=template.replace("__THEME__", (root/"replay.css").read_text(encoding="utf8"))
(root/'Ownership-replay.html').write_text(template.replace('__SAVED__',json.dumps(data,separators=(',',':'))),encoding='utf8',newline='\n')
print('Wrote',len(data)*3*96,'recorded pairs.')

