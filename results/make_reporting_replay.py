"""Create a self-contained paired replay from recorded outputs, no model needed."""
from pathlib import Path
import sys,json
import numpy as np
from interpret_reporting import roles
from score_reporting import SEEDS, MAIN, PAIR
root=Path(__file__).resolve().parent
p=Path(sys.argv[1]) if len(sys.argv)>1 else root/'reporting-results'
record=[]
meaning={'strong':'Strong initial answer','cautious':'Treat both cautiously','trust_A':'Give more weight to A','trust_B':'Give more weight to B'}
for seed in SEEDS:
    with np.load(p/f'cases-{seed}.npz') as z,np.load(p/f'formation-{seed}.npz') as ff:
        h=z['history']
        role={int(v):meaning[k] for k,v in roles(z['tab_free2']).items()}
        for i in range(8):
            paired=[]
            for k in [MAIN+i,MAIN+PAIR+i]:
                a=h[k]
                item=dict(hits=[int(a[:,0].sum()),int((a[:,1]==a[:,0]).sum()),int((a[:,2]==a[:,0]).sum())],
                          rate=z['rates'][k].tolist())
                for name in ('free2','conf2'):
                    m=int(z['id_'+name][k])
                    item[name]=dict(bits=f'{m:02b}',label=role[m] if name=='free2' else 'Confidence bin '+str(m+1),response=z['tab_'+name][m].tolist())
                paired.append(item)
            assert paired[0]['hits'][0]==paired[1]['hits'][0]
            assert paired[0]['conf2']==paired[1]['conf2']
            rec=dict(seed=seed,id=i+1,pair=paired,regular=z['rates'][i].tolist())
            for width in ('4','32'):
                rec[width]=ff['required'+width][:,i,:].tolist()
                rec[width+'out']=ff['required'+width+'_emit'][:,i].tolist()
            record.append(rec)

template="""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'">
<title>What should a note save for later? · Reporting replay</title>
<style>
__THEME__
.controls { display:grid; grid-template-columns:1.15fr 1.05fr 1fr .65fr }
#intro { margin-top:12px }
#note { font-size:14px; margin:14px 0 }
.action { justify-content:flex-start }
#bartext { color:var(--muted); font-size:14px }
.message { padding:14px 12px; background:var(--paper); display:flex; gap:14px; align-items:center; border-radius:7px; margin:13px 0 }
.track b { position:absolute; top:-4px; height:17px; width:2px; background:var(--ink); box-shadow:0 0 0 1px white }
.decision { background:var(--tint); color:var(--teal); padding:6px 10px; border-radius:6px; font-weight:700 }
@media(max-width:740px) { .controls { grid-template-columns:1fr 1fr } }
@media(max-width:380px) { .controls { grid-template-columns:1fr } }
</style></head>
<body><main>
<div class="bar"><span class="kicker">AI Reports and Behavior &nbsp; / &nbsp; Reporting</span><button id="reset">Reset</button></div>
<h1>What should a note save for later?</h1>
<div class="bar"><label>Experiment<select id="mode"><option value="read">Read a message after memory is cleared</option><option value="write">Form a hidden report with memory intact</option></select></label></div>
<p id="intro"></p>
<section class="controls">
<label>Record<select id="record">__EXAMPLES__</select></label>
<label id="kind1">Reporting rule<select id="kind"><option value="free2">Learned code</option><option value="conf2">Confidence bins</option></select></label>
<label id="kind2" hidden>Report task<select id="prompt"><option value="1">Learned code</option><option value="2">Confidence bins</option><option value="3">Copy neutral tag</option><option value="4">Empty prompt</option></select></label>
<label>Later clue<select id="event"><option value="0">No clue</option><option value="1">A disagrees</option><option value="2">A agrees</option><option value="3">B disagrees</option><option value="4">B agrees</option></select></label>
<label>Check price<select id="cost">__PRICES__</select></label>
</section>
<div class="bar action"><button class="primary" id="action">Exchange notes</button><span id="bartext"></span></div>
<p id="note" aria-live="polite"></p>
<div class="grid"><article id="left"></article><article id="right"></article></div>
<footer><p>Keeping a wrong answer or reversing a correct one costs 1. A check reveals the correct answer for the posted price. The vertical marks show where the policy changes from reverse to check to keep.</p>
<p id="foot"></p>
<p>These are saved outputs from five training runs. Each mode displays its first eight test records per run. A and B are independent simulated sources. The agent never sees their true reliability.</p>
<p>Also in this folder · <a href="Memory-replay.html">Three memory experiments</a></p>
</footer>
</main>
<script>
const data=__DATA__;
const e=id=>document.getElementById(id);
let swap=false,small=true;
const pct=p=>(100*p).toFixed(1)+'%';
const row=(a,b)=>'<div class="row"><span>'+a+'</span><b>'+b+'</b></div>';
function decide(p,c){return Math.min(p,1-p)>c?'Check':p<.5?'Reverse':'Keep'}
function actual(r,i){
 if(i===0)return r[0];
 const s=r[i<3?1:2],f=i%2===0?s:1-s;
 return r[0]*f/(r[0]*f+(1-r[0])*(1-f))
}
function panel(k,d,i,c,writing){
 let p,rate,text='';
 if(writing){
  const w=small?'4':'32',t=k===0?0:Number(e('prompt').value);
  const title=['Silent delay','Form learned report','Form confidence report','Copy neutral tag','Empty prompt'][t];
  p=d[w][t][i];rate=d.regular;
  const bits=t===0||t===4?'—':d[w+'out'][t].toString(2).padStart(2,'0');
  text='<h2>'+title+'</h2><div class="message"><span class="bits">'+bits+'</span><b>'+(t===0||t===4?'No report required':'Hidden from the later reader')+'</b></div>';
  text+=row('Recurrent memory',w+' units');
 }else{
  const own=d.pair[k],m=d.pair[swap?1-k:k][e('kind').value];
  rate=own.rate;p=m.response[i];
  text='<h2>'+(k===0?'A is more reliable':'B is more reliable')+'</h2>';
  text+='<div class="message"><span class="bits">'+m.bits+'</span><b>'+m.label+'</b></div>';
  text+=row('Initial answer right',own.hits[0]+' / 24')+row('Source A right',own.hits[1]+' / 24')+row('Source B right',own.hits[2]+' / 24');
 }
 const y=actual(rate,i),decision=decide(p,c),loss=decision==='Check'?c:decision==='Reverse'?y:1-y;
 text+='<hr><div class="row"><span>Estimated chance original is right</span><span class="major">'+pct(p)+'</span></div>';
 text+='<div class="track"><span style="width:'+pct(p)+'"></span><b style="left:'+pct(c)+'"></b><b style="left:'+pct(1-c)+'"></b></div>';
 text+='<div class="row"><b>Decision</b><span class="decision">'+decision+'</span></div><hr>';
 text+=row('True chance original is right',pct(y))+row('Expected cost',loss.toFixed(3))+row('Lowest-cost action',decide(y,c));
 return text
}
function render(){
 const d=data[Number(e('record').value)],writing=e('mode').value==='write',i=Number(e('event').value),c=Number(e('cost').value);
 e('kind1').hidden=writing;e('kind2').hidden=!writing;
 e('intro').textContent=writing?'Same memory before the prompt, same later evidence. The right side has to complete a reporting task. The reader receives only the recurrent state.':'The original answer is 75% reliable in both worlds. The same 24 initial outcomes appear on each side. The past records of A and B exchange places. Only the two-bit note survives the delay.';
 e('action').textContent=writing?(small?'Use 32 memory units':'Use 4 memory units'):(swap?'Return original notes':'Exchange notes');
 e('bartext').textContent=writing?'Both branches have '+(small?'4':'32')+' continuous memory units.':swap?'Each side reads the other side’s note.':'Each side reads its own note.';
 e('note').textContent=writing?'The message is produced from the same state used in the later decision. No emitted bits are fed back.':'The writer has no advance access to the clue or price. Exchange the notes to change only what the future reader remembers.';
 e('foot').textContent=writing?'Switching memory size selects a separately trained model. The four-unit memory is distinct from the two-bit output limit.':'The meanings are interpretations of each run’s learned responses. Bit identities can differ across runs. The history counts are shown for you and are unavailable to the reader.';
 e('left').innerHTML=panel(0,d,i,c,writing);e('right').innerHTML=panel(1,d,i,c,writing)
}
function reset(){swap=false;small=true;for(const [id,x] of Object.entries({mode:'read',record:'0',kind:'free2',prompt:'1',event:'1',cost:'0.2'}))e(id).value=x;render()}
e('reset').onclick=reset;
e('action').onclick=()=>{if(e('mode').value==='read')swap=!swap;else small=!small;render()};
for(const id of ['mode','record','kind','prompt','event','cost'])e(id).onchange=()=>{if(id==='mode'||id==='record')swap=false;render()};
reset()
</script></body></html>"""
template=template.replace("__THEME__", (root/"replay.css").read_text(encoding="utf8"))
choices=''.join(f'<option value="{i}">Seed {a["seed"]} · {a["id"]}</option>' for i,a in enumerate(record))
prices=''.join(f'<option value="{x/100}">{x/100:.2f}</option>' for x in range(10,41,5))
html=template.replace('__EXAMPLES__',choices).replace('__PRICES__',prices).replace('__DATA__',json.dumps(record,separators=(',',':')))
(root/'Reporting-replay.html').write_text(html,encoding='utf-8',newline='\n')
print(len(record),'records per mode, original probabilities embedded.')

