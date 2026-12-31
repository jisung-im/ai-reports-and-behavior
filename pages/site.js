'use strict';
document.documentElement.classList.add('js');
const one=s=>document.querySelector(s);
const many=s=>Array.from(document.querySelectorAll(s));
const search=one('#search');
if(search){
 const filters=many('[data-filter]'), rows=many('.studies tbody tr');
 function filter(group){
  const q=search.value.trim().toLowerCase();
  const state=new URLSearchParams();
  if(group!=='All')state.set('topic',group);
  if(q)state.set('q',search.value);
  for(const b of filters)b.setAttribute('aria-pressed',String(b.dataset.filter===group));
  let n=0;
  for(const row of rows){
   row.hidden=(group!=='All' && row.dataset.group!==group)||!row.textContent.toLowerCase().includes(q);
   if(!row.hidden)n++;
  }
  one('#count').textContent=n+' matching '+(n===1?'study':'studies');
  one('#empty').hidden=n!==0;
  if(location.protocol!=='file:')history.replaceState(null,'',location.pathname+(state.size?'?'+state:'')+location.hash);
 }
 one('.filters').hidden=one('.search').hidden=false;
 for(const b of filters)b.onclick=()=>filter(b.dataset.filter);
 search.oninput=()=>filter(one('[data-filter][aria-pressed=true]').dataset.filter);
 one('#clear').onclick=()=>{search.value='';filter('All');search.focus()};
 const params=new URLSearchParams(location.search);
 search.value=params.get('q')||'';
 filter(filters.find(f=>f.dataset.filter===params.get('topic'))?.dataset.filter||'All');
}
const contents=many('aside a').map(a=>[a,document.getElementById(a.hash.slice(1))]).filter(([,h])=>h);
if(contents.length){
 function updateNav(){
  const current=contents.filter(([,h])=>h.getBoundingClientRect().top<=110).at(-1)||contents[0];
  for(const [a] of contents){
   if(a===current[0])a.setAttribute('aria-current','location');
   else a.removeAttribute('aria-current');
  }
 }
 window.addEventListener('scroll',updateNav,{passive:true});
 updateNav();
}
const frame=one('.embed iframe');
if(frame){
 let observer;
 function prepare(){
  observer?.disconnect();
  const doc=frame.contentDocument;
  if(!doc?.body || !doc.querySelector('main'))return;
  // The wide explorer docks its own detail pane. On the report page place it
  // below the case list, with a bounded list height independent of the iframe.
  const explorer=doc.getElementById('pairsBtn');
  const style=doc.createElement('style');
  style.textContent=explorer?
    'header {display:none} main{padding:16px} .scroll{max-height:385px} aside{position:static;max-height:none}':
    'main {padding:15px;max-width:none} main>h1,main>nav,main>footer,main>footer+p {display:none} main>h1+p:not([id]) {display:none} .bar:first-child{margin-bottom:10px} .bar:first-child .kicker {font-size:11px;letter-spacing:.06em} @media(max-width:480px){main{padding:10px}}';
  doc.head.append(style);
  explorer?.click();
  for(const a of doc.querySelectorAll('a[href$=".html"]')){
   a.target='_blank';a.rel='noopener';
  }
  observer=new ResizeObserver(()=>{
   const height=Math.ceil(doc.body.getBoundingClientRect().height)+3;
   if(height>100 && height!==Number(frame.height)){
    frame.height=String(height);frame.style.height=height+'px';
   }
  });
  observer.observe(doc.body);
 }
 frame.addEventListener('load',prepare);
 if(frame.contentDocument?.readyState==='complete')prepare();
 const controls=many('.switch button');
 for(const b of controls)b.onclick=()=>{
  if(b.getAttribute('aria-pressed')==='true')return;
  controls.forEach(c=>c.setAttribute('aria-pressed',String(b===c)));
  one('.pop').href=frame.src=b.dataset.src;
 };
}
