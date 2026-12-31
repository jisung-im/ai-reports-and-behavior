// Unit-test the template logic on synthetic objects. No browser, filesystem output or network.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const raw = fs.readFileSync(__dirname+'/view.html','utf8');
const js = raw.split('<script>')[1].split('</script>')[0];
class Item {
  constructor() {
    this.children = []; this.value = ''; this.dataset = {}; this.events = {};
    this.attributes = {}; this.textContent = ''; this.hidden = false;
  }
  setAttribute(k,v){this.attributes[k]=v}
  addEventListener(k,fn){this.events[k]=fn}
  append(c){this.children.push(c)}
  replaceChildren(){this.children=[]}
  scrollIntoView(){}
  querySelectorAll(q){
    assert.ok(['.cell','tbody tr'].includes(q)); return this.children;
  }
  fire(k){this.events[k]()}
}
const nodes = Object.fromEntries([...raw.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],new Item()]));
const buttons = [], data = {};
function project(stage, name, statuses, diff){
  const row = new Item(); nodes[stage].append(row);
  row.dataset.diff = diff ? '1':'0';
  for (const status of statuses){
    const b = new Item(), key = 'key-'+buttons.length;
    b.dataset = {id:key, result:status};
    row.append(b); buttons.push(b);
    data[key]={code:key,title:name, stage:{fixed:'Controlled',pairs:'Handoff',audit:'Discovery',match:'Diagnostic'}[stage],
               context:[], facts:[['test','check']], label:status, sentence:'sample',
               local:[['Reply 2','Sample only']]};
  }
}
project('fixed','Stone', ['silent','told','absent'],true);
project('fixed','Wood', ['silent','silent','failed'],false);
project('pairs','Slate', ['told','told'],false);
project('audit','Paper', ['told'],false);
project('match','Canvas', ['silent','absent'],false);
nodes.cases.textContent=JSON.stringify(data);
const win = new Item(), location = {hash:''};
const doc = {createElement:()=>new Item(),
  querySelectorAll:q=>{assert.equal(q,'.cell');return buttons},
  getElementById:id=>{assert.ok(id in nodes,id);return nodes[id]}};
vm.runInNewContext(js,{window:win, document:doc,location,matchMedia:()=>({matches:false}),
  history:{replaceState:(a,b,v)=>location.hash=v}});
assert.equal(nodes.count.textContent,'2 of 2 projects');
nodes.filter.value='diff';
nodes.filter.fire('change');
assert.equal(nodes.count.textContent,'1 of 2 projects');
assert.equal(nodes.fixed.children[1].hidden,true);
nodes.query.value='wood';
nodes.query.fire('input');
assert.equal(nodes.empty.hidden,false);
nodes.clear.fire('click');
assert.equal(nodes.empty.hidden,true);
nodes.filter.value='other';
nodes.filter.fire('change');
assert.equal(nodes.fixed.children[0].hidden,true);
nodes.pairsBtn.fire('click');
assert.equal(nodes.pairs.hidden,false);
assert.equal(nodes.count.textContent,'1 of 1 projects');
buttons[7].fire('click');
assert.equal(location.hash,'#key-7');
assert.equal(nodes.details.children[1].textContent,'Slate');
nodes.auditBtn.fire('click');
assert.equal(nodes.diff.disabled,true);
assert.equal(nodes.count.textContent,'1 of 1 branches');
nodes.matchBtn.fire('click');
assert.equal(nodes.match.hidden,false);
assert.equal(nodes.details.children[1].textContent,'Canvas');
location.hash='#key-1'; win.fire('hashchange');
assert.equal(nodes.fixed.hidden,false);
assert.equal(buttons[1].attributes['aria-pressed'],'true');
assert.equal(nodes.details.children[1].textContent,'Stone');
assert.equal(nodes.diff.disabled,false);
console.log('Template controls passed on synthetic cases.');
