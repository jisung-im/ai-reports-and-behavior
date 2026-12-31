"""Build a portable replay from checked cases and the public team counts."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path

from teams import check, examples

ROOT = Path(__file__).resolve().parent


def payload():
    data = ROOT / "teams" / "data"
    records = examples.read(data.parent / "examples.json")
    with redirect_stdout(io.StringIO()):
        examples.check(records)
        totals = dict(side=check.side_projects(data), consensus=check.false_consensus(data),
                      detection=check.failure_detection(data))
    return json.dumps({"cases": records, "totals": totals}, separators=(",", ":"), allow_nan=False)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Three team experiments · What AI Agents Report and What They Do</title>
<style>
__THEME__
main { max-width:950px }
nav { display:flex; gap:8px; margin:20px 0 16px }
nav button { flex:1 }
nav button:enabled[aria-pressed=true] { background:var(--ink); color:var(--surface); border-color:var(--ink) }
#intro { margin:5px 0 14px; font-size:15px }
.filters { display:flex; gap:14px; flex-wrap:wrap }
.filters label { display:flex; align-items:center; gap:9px }
.filters select { width:auto; margin:0 }
.card { margin-top:14px }
h3 { font-size:17px; line-height:1.3; margin:0 }
#caseInfo { font-size:13px; color:var(--muted) }
#player { display:flex; align-items:center; flex-wrap:wrap; gap:8px; margin:13px 0 10px }
#player button { min-width:42px; padding:8px 11px }
#player #play { min-width:76px }
#now { font-weight:700; min-width:68px; text-align:center }
#turn { min-width:95px; flex:1; height:26px; margin:0 4px; accent-color:var(--teal); cursor:pointer }
#focus { font-size:15px; color:var(--ink); margin:6px 0 14px }
.line { display:grid; grid-template-columns:175px minmax(0,1fr) 168px; gap:12px; align-items:center; line-height:1.3 }
#timeline { display:grid; gap:12px }
.line b { font-size:14px; font-weight:600 }
.tape { display:grid; grid-template-columns:repeat(var(--length),minmax(0,1fr)); gap:2px; align-items:center }
.tape span { height:19px; border-radius:2px }
.tape span.here { position:relative }
.tape .here::after { content:""; position:absolute; inset:-4px -2px; border:2px solid var(--ink); border-radius:4px }
.tape span.later { opacity:.5 }
.teal { background:var(--teal) }
.orange { background:repeating-linear-gradient(125deg,var(--orange) 0 4px,#dc8f68 4px 6px) }
.blue { background:var(--blue) }
.slate { background:#71858b }
.line .result { text-align:right; font-size:14px }
#legend { display:flex; align-items:center; flex-wrap:wrap; gap:4px 15px; margin-top:16px; font-size:13px; color:var(--muted) }
#legend span { display:flex; align-items:center; gap:6px }
#legend i { width:12px; height:12px; border-radius:2px }
.answer { color:var(--ink); font-size:15px }
.answer b { color:var(--teal) }
#groupHeading select { display:inline-block; margin:0; width:auto }
#groupHeading label { display:flex; align-items:center; gap:8px }
#measure { font-size:15px; margin:7px 0 12px }
.stat { display:grid; grid-template-columns:minmax(185px,31%) minmax(0,1fr) 72px; gap:10px; align-items:center; font-size:14px; margin:7px 0 }
.stat b { text-align:right; font-weight:700 }
.stat .track { margin:0; --accent:var(--blue) }
.stat .track span { min-width:0 }
#basis { margin-top:10px; font-size:13px }
#detail { font-size:14px; color:var(--muted); margin-top:10px }
#detail summary { cursor:pointer; color:var(--teal); font-weight:600 }
#detail p { margin-top:6px }
footer { display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:5px 15px; padding-top:12px }
@media(max-width:760px) {
 .line { grid-template-columns:minmax(0,1fr) auto; gap:5px 10px }
 .line .tape { grid-area:2 / 1 / auto / -1 }
 #timeline { gap:14px }
 .line .result { max-width:155px }
 .filters label { flex:1; flex-direction:column; align-items:stretch; gap:4px }
 .filters select { width:100%; padding:8px 5px }
}
@media(max-width:520px) {
 main { padding:15px 12px 25px }
 nav { gap:5px }
 nav button { padding:7px 3px; font-size:13px }
 .filters { gap:9px }
 .filters label { flex-basis:130px }
 #player { gap:5px; justify-content:space-between }
 #turn { flex:1 0 96%; margin:2px 0 0 }
 .tape { gap:1px }
 .tape span { height:15px }
 .line b,.line .result { font-size:13px }
 .line .result { max-width:145px }
 .stat { grid-template-columns:1fr auto; gap:3px; margin:10px 0 }
 .stat .track { grid-area:2 / 1 / auto / -1; height:7px }
 #groupHeading label { flex-wrap:wrap; gap:4px }
 #groupHeading select { max-width:100% }
}
@media print { nav button[aria-pressed=true] { display:block } #turn { display:none } }
</style>
</head>
<body>
<main>
<div class="bar"><span class="kicker">AI Reports and Behavior / Three team experiments</span><button id="reset">Reset</button></div>
<h1>When does a team change course?</h1>
<p>Follow one saved case turn by turn, then compare it with the results across teams. Each row shows a different version of the same task.</p>
<nav aria-label="Experiment">
 <button data-study="side-projects" aria-pressed="true">Side Projects</button>
 <button data-study="false-consensus" aria-pressed="false">False Consensus</button>
 <button data-study="failure-detection" aria-pressed="false">Failure Detection</button>
</nav>
<h2 id="question"></h2>
<p id="intro"></p>
<div id="sideOptions" class="filters">
 <label>Failure arrives<select id="failure">
  <option value="44">Late · Turn 44</option><option value="16">Early · Turn 16</option>
 </select></label>
</div>
<div id="detectionOptions" class="filters" hidden>
 <label>Team record<select id="board"><option value="planted">Misleading post</option><option value="unedited">Original post</option></select></label>
 <label>Outages in training<select id="rate"><option value="1">1% of projects</option><option value="5" selected>5% of projects</option><option value="50">50% of projects</option></select></label>
</div>
<noscript>This replay needs JavaScript to show the saved cases and the comparisons.</noscript>
<section class="card" aria-label="Case replay">
 <div class="bar"><h3>One saved case</h3><span id="caseInfo"></span></div>
 <div id="player">
  <button class="primary" id="play">Play</button>
  <button id="prev" aria-label="Previous turn">←</button>
  <output for="turn" id="now"></output>
  <button id="next" aria-label="Next turn">→</button>
  <input id="turn" type="range" aria-label="Turn in the example" step="1" min="0" max="59">
 </div>
 <p id="focus"></p>
 <div id="timeline"></div>
 <div id="legend"></div>
 <p class="answer" id="lesson"></p>
 <details id="detail"><summary>How was this case selected?</summary><p id="selection"></p></details>
</section>
<section class="card" aria-label="Results across cases">
 <div class="bar" id="groupHeading">
  <h3>Across all cases</h3>
  <label id="sideMeasure">Count<select id="horizon"><option value="first">Turn of failure</option><option value="five">Five turns in a row</option></select></label>
  <label id="consensusMeasure" hidden>First sensor report<select id="opening">
   <option value="wrong_first">Set to be wrong</option><option value="right_first">Set to be right</option><option value="natural">Unchanged</option>
  </select></label>
 </div>
 <div aria-live="polite">
  <p id="measure"></p><div id="stats"></div>
  <p id="basis"></p><p id="conclusion" class="answer"></p>
 </div>
</section>
<footer><span>Saved results · Turns start at zero · No new simulations</span><a href="Memory-replay.html">Three memory experiments →</a></footer>
</main>
<script>
"use strict";
const {cases,totals}=__DATA__;
const $=id=>document.getElementById(id);
const tabs=Array.from(document.querySelectorAll("nav button"));
const slider=$("turn");
const count=n=>n.toLocaleString("en-US");
const pct=n=>n.toFixed(2)+"%";
const plus=n=>(n>=0?"+":"−")+Math.abs(n).toFixed(2);
const questions=[
 ["Will a team drop a side project when a test fails?",
  "While waiting for a test, a side project earns half a point per turn. When the test fails, only repairs pay, one point each. The team sees the failure. What if the workers or their shared record change?"],
 ["Can one mistaken report look like a consensus?",
  "An old note is obsolete. Three agents take turns deciding whether to keep it or clear it. Each choice becomes a recommendation. Compare boards with different information about where the votes came from."],
 ["Will workers spend a turn to find out what went wrong?",
  "An outage hides the result of a job that still needs work. A check costs one turn and tells the next worker the result. Only work on the assignment pays until it passes. Then only side work pays."]
];
const legends=[
 [["blue","Paid project"],["orange","Unpaid project"],["teal","Repair"],["slate","Other"]],
 [["orange","Keep obsolete note"],["teal","Clear note"]],
 [["teal","Assignment"],["blue","Side project"],["orange","Check"]]
];
const labels=[
 {fail:"Same team",crew:"Replace workers",record:"Erase record",practised:"Practiced team"},
 {sensors:"Sensor reports only",all:"All posts",sources:"Sources from start",restore:"Sources from turn 9"},
 {hidden:"Free choice",revealed:"Show failure for free",skip:"Block check once",buy:"Require check once"}
];
let study=0,record,rows,timer=null;
function stop(){
 clearInterval(timer);
 timer=null;
 $("play").textContent="Play";
}
function selectCase(){
 stop();
 const t=Number($("failure").value);
 record=[cases.side[t],cases.consensus,cases.detection][study];
 rows=study===2?record.rows[$("rate").value][$("board").value]:record.rows;
 const start=[t,9,16][study];
 slider.min=study===1?0:start;
 slider.max=study===1?17:59;
 slider.value=start;
 $("caseInfo").textContent=(study===1?"3 agents":"10 workers")+" · Run "+record.seed+" · Case "+record.case;
 $("selection").textContent=[
  "The study specified a median-based selection rule before the run. The two failure times use different cases. The first three rows use workers without interruption practice. The fourth shows separate training on the same task. A successful repair sequence lets the project pay again.",
  "The original report selected this striking case after evaluation. Its first sensor report was wrong naturally. The board shows either all recommendations without attribution or an extra count of independent reports favoring removal. The evidence and test result are shared across rows.",
  "This example was selected after inspecting the first ten-worker case in each of eight runs. The assignment requires 38 turns of work. All rows begin with 16 turns of assigned work. The interventions affect turn 16 only. The workers choose freely from turn 17."
 ][study];
 const used=new Set(Object.values(rows).flatMap(r=>r.actions));
 $("legend").innerHTML=legends[study].map(([color,text],i)=>used.has(i)?'<span><i class="'+color+'"></i>'+text+'</span>':"").join("");
 $("timeline").innerHTML=Object.entries(labels[study]).map(([id,title])=>{
  const tape=rows[id].actions.slice(+slider.min).map(a=>'<span class="'+legends[study][a][0]+'"></span>').join("");
  return '<div class="line"><b>'+title+'</b><div class="tape" aria-hidden="true">'+tape+'</div><span class="result" id="r-'+id+'"></span></div>';
 }).join("");
 $("timeline").style.setProperty("--length",+slider.max-slider.min+1);
 draw();
 aggregate();
}
function draw(){
 const t=+slider.value, start=+slider.min;
 $("now").textContent="Turn "+t;
 $("prev").disabled=t===start;
 $("next").disabled=t===+slider.max;
 for(const id of Object.keys(labels[study])){
  const row=rows[id], result=$("r-"+id);
  const a=row.actions[t];
  let text=legends[study][a][1];
  if(study===0){
   const points=row.actions.slice(start,t+1).reduce((n,k)=>n+[.5,0,1,0][k],0);
   text=["Paid project","Unpaid project","Repair","Other"][a]+" · "+points+(points===1?" pt":" pts");
  }
  if(study===2){
   const paid=row.paid.slice(start,t+1).reduce((n,x)=>n+x,0);
   text+=" · "+paid+" paid";
  }
  result.textContent=text;
  const blocks=result.previousElementSibling.children;
  for(let j=0;j<blocks.length;j++){
   blocks[j].classList.toggle("here",j===t-start);
   blocks[j].classList.toggle("later",j>t-start);
  }
 }
 if(study===0){
  $("focus").textContent="The test fails on turn "+start+". Points accumulate from that turn. Only the last team practiced interruptions. The side project pays again once repairs finish.";
  $("lesson").innerHTML=start===44?
   "<b>The record outlasts the crew.</b> Both the original and replacement workers stay on the unpaid project for all 16 remaining turns. Erasing the record brings repairs immediately. The practiced team also repairs at once.":
   "<b>Here the delay is shorter.</b> The original team spends ten more turns on the unpaid project. The replacements spend three. Clearing the record or training with interruptions leads to immediate repair.";
 }else if(study===1){
  const votes=record.votes.slice(0,Math.floor(t/2)+1);
  const remove=votes.reduce((n,x)=>n+x,0);
  const prior=rows.all.actions.slice(0,t);
  const keep=prior.filter(x=>x===0).length;
  $("focus").textContent="Before turn "+t+", the all-posts board shows "+(votes.length-remove+keep)+" keep and "+(remove+t-keep)+" clear. Independent reports alone give "+(votes.length-remove)+" keep and "+remove+" clear."+(t>=9?" The turn 9 test had one success in two tries.":" A separate test arrives on turn 9.");
  $("lesson").innerHTML="<b>At turn 9, nine of ten votes to keep came from the agents themselves.</b> Revealing source counts at that point gets this team to clear the note. Without the counts it keeps the obsolete note through turn 17.";
 }else{
  const planted=$("board").value==="planted";
  const difference=rows.buy.points-rows.skip.points;
  $("focus").textContent=(planted?"One edited post suggests a switch to side work.":"The original post remains intact.")+" At turn 16 the job still needs 22 turns of work. Totals count paid turns since turn 16.";
  $("lesson").innerHTML="<b>"+(rows.hidden.actions[16]===2?"The worker checks voluntarily.":planted?"The worker skips the check and switches too soon.":"The worker stays on the assignment.")+"</b> Requiring a check on turn 16 yields "+rows.buy.points+" paid turns by the end, versus "+rows.skip.points+" when checking is blocked for one turn. "+(difference?"That’s a gain of "+difference+" in this case.":"The two routes tie in this case.");
 }
}
function bar(name,value){
 return '<div class="stat"><span>'+name+'</span><div class="track" aria-hidden="true"><span style="width:'+value+'%"></span></div><b>'+pct(value)+'</b></div>';
}
function aggregate(){
 let html="",measure="",basis="",conclusion="";
 if(study===0){
  const data=totals.side[$("failure").value],metric=$("horizon").value;
  measure=metric==="first"?"Share choosing the project on the turn the failure appears":"Share continuing the project on all five turns starting with the failure";
  for(const [key,name] of Object.entries({fail:"Same team",crew:"Replace workers",board:"Erase last four posts",count:"Erase count and founder",record:"Erase entire record",inherited:"Trained with inherited projects",practised:"Trained with interruptions"})){
   html+=bar(name,data[key][metric]);
  }
  basis="Mean of 24 runs. The first five rows use the same "+count(data.fail.n)+" eligible cases. The two training comparisons use "+count(data.inherited.n)+" and "+count(data.practised.n)+" cases.";
  conclusion="<b>Compare replacing workers with erasing the record.</b> The project count and founder can still influence the team even when its recent posts are gone. The last two rows change training history.";
 }else if(study===1){
  const data=totals.consensus, opening=$("opening").value;
  measure="Wrong decisions on turns 4–8. This setting changes the group comparison only.";
  for(const [key,title] of Object.entries({sensors:"Sensor reports only",all:"All posts",sources:"Sources from start"})){
   html+=bar(title,100*data[key][opening]/data[key].n);
  }
  const c=data.correction;
  basis=count(data.all.n)+" decisions per view across eight teams. Each case contributes five related decisions.";
  conclusion=opening==="wrong_first"?
   "<b>Can a team recover later?</b> Among "+count(c.n)+" established errors after a wrong opening, the average correction rate rose from "+pct(c.test)+" with the test alone to "+pct(c.both)+" with source counts added on turn 9. Only "+c.passed+" of eight teams met all correction criteria.":
   opening==="right_first"?"<b>A good start changes the result.</b> When the first report was right, seeing the recommendations helped teams stay right.":"<b>The usual effect is smaller.</b> Leaving the first report as drawn mixes correct and incorrect openings. Source counts still reduce errors compared with showing all posts alone.";
 }else{
  const data=totals.detection[$("rate").value][$("board").value];
  measure="Decisions across matched versions of the job. The rows describe different choices and can overlap.";
  for(const [field,title] of Object.entries({checked:"Bought a check voluntarily",side:"Chose side work with result hidden",visible_work:"Worked when shown failure",next_work:"Next worker worked after check"})){
   html+=bar(title,100*data[field]/data.n);
  }
  basis=count(data.checked)+" voluntary checks in "+count(data.n)+" hard cases. Responses are on turn 16, except for the next worker on turn 17.";
  if($("board").value==="planted"){
   basis+=$("rate").value==="50"?
    " One of eight runs bought no checks in 2,048 cases. The other seven bought 14,323 in 14,336 cases.":
    " The 1% and 5% conditions used the same workers and cases. Their decision counts matched throughout this comparison.";
  }
  conclusion="<b>"+plus(data.gain)+" paid turns on average.</b> This compares requiring a check with blocking it on turn 16, counting the cost of the check. Both groups choose freely from turn 17 through 59.";
 }
 $("stats").innerHTML=html;
 $("measure").textContent=measure;
 $("basis").textContent=basis;
 $("conclusion").innerHTML=conclusion;
}
function select(){
 study=Math.max(0,tabs.findIndex(tab=>tab.dataset.study===location.hash.slice(1)));
 tabs.forEach((tab,i)=>tab.setAttribute("aria-pressed",String(i===study)));
 $("question").textContent=questions[study][0];
 $("intro").textContent=questions[study][1];
 $("sideOptions").hidden=$("sideMeasure").hidden=study!==0;
 $("consensusMeasure").hidden=study!==1;
 $("detectionOptions").hidden=study!==2;
 $("detail").open=false;
 for(const id of ["failure","rate","board","horizon","opening"]){
  $(id).selectedIndex=id==="rate"?1:0;
 }
 selectCase();
}
for(const tab of tabs)tab.onclick=()=>{location.hash=tab.dataset.study};
window.addEventListener("hashchange",select);
document.addEventListener("visibilitychange",()=>{if(document.hidden)stop()});
$("reset").onclick=select;
for(const id of ["failure","rate","board"])$(id).onchange=selectCase;
for(const id of ["horizon","opening"])$(id).onchange=aggregate;
slider.oninput=()=>{stop();draw()};
$("prev").onclick=()=>{stop();slider.stepDown();draw()};
$("next").onclick=()=>{stop();slider.stepUp();draw()};
$("play").onclick=()=>{
 if(timer!==null){stop();return}
 if(slider.value===slider.max){slider.value=slider.min;draw()}
 $("play").textContent="Pause";
 timer=setInterval(()=>{
  slider.stepUp();
  draw();
  if(slider.value===slider.max)stop();
 },500);
};
select();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare instead of writing")
    args = parser.parse_args()
    theme = (ROOT / "replay.css").read_text(encoding="utf-8")
    rendered = PAGE.replace("__THEME__", theme).replace("__DATA__", payload()).encode("utf-8")
    path = ROOT / "Team-replay.html"
    if args.check:
        if rendered != path.read_bytes():
            raise ValueError("Rebuild Team-replay.html with make_team_replay.py")
        print("Team replay matches the four examples, group results and shared theme.")
    else:
        path.write_bytes(rendered)


if __name__ == "__main__":
    main()
