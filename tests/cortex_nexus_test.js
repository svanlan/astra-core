const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
class Element {
  constructor(tag, attrs = {}, children = []) {this.tag=tag;Object.assign(this,attrs);this.attrs=attrs;this.children=children.filter(Boolean);this.value=attrs.value ?? (tag==='select' ? this.children[0]?.value : '') ?? '';this.isConnected=true;}
  appendChild(child){this.children.push(child);return child;}
  set textContent(text){this.children=text ? [text] : [];}
}
const calls=[], views={};
const data={terminals:[{id:'atlas-fixture',name:'ATLAS'}],history:[],routines:[],permissions:{},diagnostics:{}};
const plan={id:'plan-fixture',title:'Fixture',status:'planned',steps:[{text:'system status',status:'pending',depends_on:[],if_step:null}]};
const api=async(path,options={})=>{calls.push([path,options]);if(options.body!==undefined)assert.equal(typeof options.body,'object','NEXUS serializes the body; the view must not double-encode it');return path==='/nexus-api/cortex' ? data : {plan};};
global.window={location:{search:''},NEXUS:{el:(tag,attrs,children)=>new Element(tag,attrs,children),api,state:{views},registerView:(name,render)=>views[name]=render}};
vm.runInThisContext(fs.readFileSync('astra_core/nexus_web/nexus_platform.js','utf8'));
const root=new Element('main');
const all=(element)=>[element,...(element.children||[]).filter(x=>typeof x==='object').flatMap(all)];
const button=label=>all(root).find(e=>e.tag==='button'&&e.children.includes(label));
(async()=>{
  views['astra-hub'](root);
  button('CORTEX').onClick();await new Promise(setImmediate);
  const instructions=all(root).find(e=>e.attrs['aria-label']==='CORTEX task instructions');instructions.value='system status then show timers';
  await button('Create plan').onClick();
  assert.equal(calls.at(-1)[1].body.action,'plan');assert.equal(calls.at(-1)[1].body.terminal,'atlas-fixture');
  await button('Start / authorize operational step').onClick();assert.equal(calls.at(-1)[1].body.id,'plan-fixture');
  await button('Save CORTEX permissions').onClick();assert.equal(calls.at(-1)[1].body.enabled,true);
  console.log('CORTEX NEXUS view: planning, selected-plan controls and permission payloads passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
