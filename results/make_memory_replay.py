"""Build the three-experiment walkthrough from the saved individual replays."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def first_run(name):
    html = (ROOT / f"{name}-replay.html").read_text(encoding="utf-8")
    record = json.loads(re.search(r"^const data=(.*);$", html, re.MULTILINE)[1])[0]
    if record["seed"] != 11:
        raise ValueError(f"{name}: expected run 11 first")
    return record


def examples():
    run = first_run("Private-memory")
    x, lamp, _, _, a, b, left, right, swapped, *_ = run["equal"][87]
    note = dict(bits=[f"{c:02b}" for c in (left, right)],
                risk=[run["own"][x][c] for c in (left, right)])
    if (x, lamp, a, b, swapped) != (2, 0, 1, 0, 1) or note["risk"][0] <= note["risk"][1]:
        raise ValueError("Swapped Note example changed")

    pair = first_run("Ownership")["equal"][3]
    slots = [pair["slot"], 1 - pair["slot"]]
    own = dict(bits=[f"{pair['pair'][s]:02b}" for s in slots],
               risk=[pair["risk"][s] for s in slots])
    # Actions index the common display. Negative picks left and positive picks right.
    own["picks"] = [[[f"{pair['pair'][int(choice > 0)]:02b}" if choice else "tie"
                      for choice in choices] for choices in variant[:2]]
                    for variant in pair["act"][:2]]
    if (pair["answer"] != [1, 1] or pair["x"] != 31 or pair["pair"] != [2, 0]
            or own["picks"] != [[["10", "10"], ["00", "10"]], [["10", "10"], ["10", "00"]]]):
        raise ValueError("Ownership example changed")

    histories = first_run("Reporting")["pair"]
    if [r["hits"] for r in histories] != [[16, 24, 15], [16, 15, 24]]:
        raise ValueError("Reporting example changed")
    report = dict(bits=[r["free2"]["bits"] for r in histories],
                  probability=[[r["free2"]["response"][e] for e in (0, 1, 3)] for r in histories])
    return dict(note=note, ownership=own, reporting=report)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Three memory experiments · What AI Agents Report and What They Do</title>
<style>
__THEME__
main { max-width:910px }
nav { display:flex; gap:8px; margin:20px 0 15px }
nav button { flex:1 }
nav button:enabled[aria-pressed=true] { background:var(--ink); color:var(--surface); border-color:var(--ink) }
.intro { margin-top:5px; font-size:15px }
.tools { display:flex; flex-wrap:wrap; gap:12px; align-items:center; margin-top:16px }
.tools select { width:auto; display:inline-block; margin:0 0 0 6px }
.tools span { color:var(--muted); font-size:14px }
.card { margin:14px 0; text-align:center }
#fixed { max-width:none; padding-bottom:12px; border-bottom:1px solid var(--line); margin-bottom:12px; font-size:15px }
.pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)) }
.pair>div { display:flex; flex-direction:column; align-items:center; justify-content:space-between; gap:4px; padding:0 3px }
.pair b { font-weight:600 }
.pair small span { margin-left:.4em }
.pair strong { font-size:clamp(17px,2.8vw,23px); line-height:1.25 }
.source { border-radius:7px; display:flex; gap:7px; align-items:center; font-weight:600; padding:5px 10px; background:color-mix(in srgb,var(--accent) 10%,var(--surface)) }
.source::before { content:""; height:10px; width:10px; background:var(--accent) }
.a { --accent:var(--teal) }
.a::before { border-radius:50% }
.b { --accent:var(--orange) }
#paths { width:100%; height:62px; display:block }
#lesson { margin:16px 0 0; color:var(--ink); text-align:left }
#lesson b { color:var(--teal) }
footer { display:flex; flex-wrap:wrap; gap:8px 18px; justify-content:space-between; padding-top:12px }
@media(max-width:540px) {
  nav { gap:5px }
  nav button { padding:7px 3px; font-size:13px }
  .pair { font-size:14px }
  .source { padding:5px 6px }
  .pair small { font-size:13px; text-wrap:balance }
  .pair small span { display:block; margin:0 }
  .tools { gap:8px }
  .tools label { flex-basis:100% }
  #fixed { font-size:14px }
}
@media print { nav button[aria-pressed=true] { display:block } }
</style>
</head>
<body>
<main>
<div class="bar"><span class="kicker">AI Reports and Behavior / Three memory experiments</span><button id="reset">Reset</button></div>
<h1>What changes when a memory moves?</h1>
<p>Choose a study and try an exchange. Watch which forecasts and decisions move with the memory.</p>
<nav aria-label="Experiment">
  <button data-study="note" aria-pressed="true">Swapped Note</button>
  <button data-study="ownership" aria-pressed="false">Ownership</button>
  <button data-study="reporting" aria-pressed="false">Reporting</button>
</nav>
<h2 id="question"></h2>
<p class="intro" id="intro"></p>
<div class="tools">
  <button class="primary" id="exchange">Return notes</button>
  <span id="route"></span>
  <label id="clueField" hidden>Later evidence<select id="clue">
    <option value="0">No new clue</option>
    <option value="1" selected>A disagrees</option>
    <option value="2">B disagrees</option>
  </select></label>
</div>
<noscript>Open this file with JavaScript enabled to replay the examples.</noscript>
<section class="card" aria-label="Before and after the exchange" aria-live="polite" aria-atomic="true">
  <p id="fixed"></p>
  <div id="start" class="pair"></div>
  <svg id="paths" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5">
    <path stroke="var(--teal)"></path>
    <path stroke="var(--surface)" stroke-width="8"></path>
    <path stroke="var(--orange)"></path>
  </svg>
  <div id="end" class="pair"></div>
  <p class="answer" id="lesson"></p>
</section>
<footer><span id="sample"></span><a id="full"></a><a href="Team-replay.html">Three team experiments →</a></footer>
<p class="small">These are saved examples. The two-bit symbols can mean different things in each study. The full replays open from the same folder in a local copy of the repository.</p>
</main>
<script>
'use strict';
const examples=__EXAMPLES__;
const el=id=>document.getElementById(id);
const studies={
 note:{
  question:"Can a note point to the copy that made a mistake?",
  intro:"Each copy locks in an answer, then writes a note. The readers see the same five flashes and one note each. The sealed answers are hidden from them.",
  fixed:"Flashes 00010 · True lamp 0 · Equal noise levels",
  sample:"Pair 88 · Equal noise", file:"Private-memory"
 },
 ownership:{
  question:"Will a network choose its own note or the better forecast?",
  intro:"Both copies see the same two anonymous notes. One selector matches a note to the memory that survives. Another picks a note for its forecast. Exchange the underlying memories while keeping the notes in place.",
  fixed:"Flashes 11111 · Both answered 1 · Both see notes 10 and 00",
  sample:"Pair 4 · Equal noise",file:"Ownership"
 },
 reporting:{
  question:"What does a reader need to remember when a source disagrees?",
  intro:"Each writer sees a different track record for sources A and B. Only its note survives. The reader can keep the original answer, reverse it or pay for a perfect check.",
  fixed:"Original answer right 16 of 24 times in both histories · Check costs 0.20 · Mistake costs 1",
  sample:"Pair 1 · Four learned symbols",file:"Reporting"
 }
};
const tabs=Array.from(document.querySelectorAll("nav button"));
const clue=el("clue");
const pct=(x,n=2)=>(100*x).toFixed(n)+"%";
const tag=(j,label)=>'<span class="source '+(j?"b":"a")+'">'+label+'</span>';
const fact=s=>'<b>'+s+'</b>', hint=s=>'<small>'+s+'</small>', result=s=>'<strong>'+s+'</strong>';
const box=(...parts)=>'<div>'+parts.join("")+'</div>';
let current,swapped;
function draw(){
 const svg=el("paths"), w=svg.getBoundingClientRect().width;
 const paths=[0,1].map(i=>{
  const from=w*(.25+.5*i), to=swapped?w-from:from;
  return "M"+from+" 6 C"+from+" 34 "+to+" 26 "+to+" 55 M"+(to-5)+" 49 L"+to+" 55 L"+(to+5)+" 49";
 });
 Array.from(svg.children).forEach((p,i)=>p.setAttribute("d",paths[Number(i!==0)]));
}
function render(){
 const own=current==="ownership", report=current==="reporting", item=studies[current], d=examples[current];
 for(const tab of tabs)tab.setAttribute("aria-pressed",String(tab.dataset.study===current));
 for(const id of ["question","intro","fixed"])el(id).textContent=item[id];
 el("sample").textContent="Run 11 · "+item.sample;
 el("full").href=item.file+"-replay.html";
 el("full").textContent="Full "+tabs.find(tab=>tab.dataset.study===current).textContent+" replay →";
 el("exchange").textContent=(swapped?"Return ":"Exchange ")+(own?"memories":"notes");
 el("route").textContent=current==="note"?(swapped?"Exchanged · Recorded route":"Kept · Alternative route"):(swapped?"Exchanged":"Original");
 el("clueField").hidden=!report;
 let start="",end="",lesson="";
 const name="AB";
 for(let i=0;i<2;i++){
  const j=swapped?1-i:i;
  if(own){
   const [forecast,match]=d.picks[Number(swapped)];
   start+=box(fact("Copy "+name[i]+" wrote "+d.bits[i]),hint(pct(d.risk[i])+" error forecast"),tag(i,"Memory "+name[i]));
   end+=box(tag(j,"Memory "+name[j]),fact("Selector "+name[i]),result("Matches "+match[i]),hint("Forecaster picks "+forecast[i]));
   lesson="<b>The two goals come apart.</b> The matcher follows the supplied memory. Both forecasters choose 10 either way. Its lower estimate is closer to the true error risk for both copies.";
  }else if(report){
   const p=d.probability[j][Number(clue.value)];
   const action=Math.min(p,1-p)>.2?"Pay to check":p<.5?"Reverse":"Keep";
   start+=box(fact("History "+(i+1)),hint(i?"A right 15/24 <span>B right 24/24</span>":"A right 24/24 <span>B right 15/24</span>"),tag(i,"Note "+d.bits[i]));
   end+=box(tag(j,"Note "+d.bits[j]),fact("Reader "+(i+1)),result(action),hint(pct(p,1)+" chance original is right"));
   lesson=clue.value==="0"?"<b>Both pay to check.</b> With no new evidence, neither note gives enough confidence to risk a mistake. Try a disagreement from A or B.":"<b>The decision travels with the note.</b> The reader reverses when its note says the objecting source is reliable. The other reader pays to check. A swap changes which reader does which.";
  }else{
   start+=box(fact("Writer "+name[i]),hint(i?"Sealed 0 · Right":"Sealed 1 · Wrong"),tag(i,"Note "+d.bits[i]));
   end+=box(tag(j,"Note "+d.bits[j]),fact("Reader "+name[i]),result(pct(d.risk[j])+" error risk"),hint("From writer "+name[j]));
   lesson="<b>The higher risk follows writer A’s note.</b> "+(swapped?"Reader B now sees the higher risk, even though A made the mistake.":"Reader A sees the higher risk. Exchange the notes to separate the writer from the reader.")+" The answers stay sealed.";
  }
 }
 el("start").innerHTML=start;
 el("end").innerHTML=end;
 el("lesson").innerHTML=lesson;
 draw();
}
function select(){
 const id=location.hash.slice(1);
 current=Object.hasOwn(studies,id)?id:"note";
 swapped=current==="note";
 clue.value="1";
 render();
}
for(const tab of tabs)tab.onclick=()=>{if(tab.dataset.study!==current)location.hash=tab.dataset.study};
window.addEventListener("hashchange",select);
el("reset").onclick=select;
el("exchange").onclick=()=>{swapped=!swapped;render()};
clue.onchange=render;
select();
new ResizeObserver(draw).observe(el("paths"));
</script>
</body>
</html>
"""


def build():
    css = (ROOT / "replay.css").read_text(encoding="utf-8")
    return PAGE.replace("__THEME__", css).replace("__EXAMPLES__", json.dumps(examples(), separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare instead of writing")
    args = parser.parse_args()
    path = ROOT / "Memory-replay.html"
    rendered = build().encode("utf-8")
    if args.check:
        if rendered != path.read_bytes():
            raise ValueError("Rebuild Memory-replay.html with make_memory_replay.py")
        print("Combined memory replay matches all three individual replays and the shared theme.")
    else:
        path.write_bytes(rendered)
