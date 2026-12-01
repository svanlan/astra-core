const $ = id => document.getElementById(id);
const stage = $('workspace');
const storageKey = 'astra.nexus.workspace.v1';
let recoverySnapshot, recoverySelection;
const specs = {
  mediaManagement: {label:"Media Management",category:"Operations",icon:"▤",size:[365,230],minimum:[280,180],draw:mediaManagement},
  recoveryManagement: {label:"Recovery Management",category:"Diagnostics",icon:"↻",size:[410,250],minimum:[300,190],draw:recoveryManagement},
  mediaInfrastructure: {label:"Infrastructure Status",category:"Diagnostics",icon:"⌘",size:[415,345],minimum:[300,240],draw:mediaInfrastructure},
  infrastructure: {label:'AEGIS Infrastructure',category:'Diagnostics',icon:'⌘',size:[360,275],minimum:[265,205],draw:infrastructure},
  home: {label:'Home Assistant',category:'Diagnostics',icon:'⌂',size:[370,310],minimum:[280,230],draw:home},
  incidents: {label:'Incident Center',category:'Diagnostics',icon:'◇',size:[380,290],minimum:[280,210],draw:incidents},
  neural: {label:'ASTRA Neural Core', category:'Intelligence', icon:'◉', size:[390,330], minimum:[275,235], draw:neural},
  overview: {label:'System Overview', category:'Operations', icon:'▣', size:[320,260], minimum:[270,205], draw:overview},
  quickTerminal: {label:'Quick Terminal', category:'Operations', icon:'›_', size:[760,500], minimum:[410,320], draw:quickTerminal},
  terminals: {label:'Terminal Registry', category:'Operations', icon:'▤', size:[320,250], minimum:[270,195], draw:terminals},
  engineering: {label:'Engineering Telemetry', category:'Engineering', icon:'▥', size:[370,255], minimum:[280,220], draw:engineering},
  intelligence: {label:'Intelligence Status', category:'Intelligence', icon:'◇', size:[326,245], minimum:[280,210], draw:intelligence},
  events: {label:'System Events', category:'Diagnostics', icon:'≡', size:[460,260], minimum:[295,210], draw:events},
};
const presets = {
  COMMAND:['overview','neural','terminals','engineering','intelligence','events'],
  ENGINEERING:['engineering','overview','intelligence','events'],
  INTELLIGENCE:['neural','intelligence','overview','events'],
  AEGIS:['infrastructure','mediaInfrastructure','recoveryManagement','home','incidents','events'],
  DIAGNOSTICS:['events','overview','terminals','engineering'],
};
const windows = new Map();
const eventState = {paused:false, cleared:0, filter:'all', rows:[]};
let aegis = null, aegisFetched = 0;
let snapshot = null, lastRefresh = 0, offline = false, fetchPending = false, editing, arranging;
const makeWorkspace = (name, preset) => ({name, preset, panels:{}, seeded:false});
const makeDefaults = () => ({selected:'COMMAND', snap:true, motion:true, dock:true, spaces:
  Object.fromEntries(Object.keys(presets).map(name => [name,makeWorkspace(name,name)]))});
function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (!saved?.spaces || !Object.hasOwn(saved.spaces,saved.selected)) return makeDefaults();
    for (const [id, space] of Object.entries(saved.spaces)) {
      if (!space || typeof space.name !== 'string' || !space.panels) return makeDefaults();
      for (const [key, win] of Object.entries(space.panels)) {
        if (!Object.hasOwn(specs,key) || !win || !['x','y','w','h','z'].every(field => Number.isFinite(win[field])))
          delete space.panels[key];
      }
      if (id in presets) space.preset = id;
    }
    for (const key of Object.keys(presets)) saved.spaces[key] ??= makeWorkspace(key,key);
    return saved;
  } catch { return makeDefaults(); }
}
let settings = load();
const current = () => settings.spaces[settings.selected];
function save() {
  try { localStorage.setItem(storageKey,JSON.stringify(settings)); }
  catch { notice('Local layout storage is unavailable.'); }
}
function el(tag, text, cls) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}
function button(label, action, symbol, className) {
  const b = el('button',symbol ?? label,className); b.type = 'button';
  if (symbol !== undefined) { b.setAttribute('aria-label',label); b.title = label; }
  b.addEventListener('click',action); return b;
}
let toastTimer;
function notice(text) {
  $('toast').textContent = text; clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {$('toast').textContent = '';},4500);
}
const clamp = (v, min, max) => Math.max(min,Math.min(v,max));
const canvasWidth = () => Math.max(1,stage.clientWidth);
const mobile = matchMedia('(max-width: 720px)');
function bottom() {
  return Math.max(570,innerHeight-164,...Object.values(current().panels).filter(w => !w.closed && !w.min).map(w=>w.y+w.h+12));
}
function seed(space) {
  if (space.seeded) return;
  space.seeded = true;
  const ids = presets[space.preset] ?? presets.COMMAND;
  const width = canvasWidth(), cols = width >= 930 ? 3 : width >= 625 ? 2 : 1;
  const gap = 12, tile = Math.floor((width-gap*(cols+1))/cols);
  ids.forEach((key,i) => {
    const h = i < cols ? 320 : 248;
    space.panels[key] = {x:gap+(tile+gap)*(i%cols), y:gap+332*Math.floor(i/cols), w:tile,h,z:i+1};
  });
}
function normalize(win, key) {
  const width = canvasWidth();
  const [minW,minH] = specs[key].minimum;
  win.w = clamp(win.w,Math.min(minW,width),width);
  win.h = clamp(win.h,minH,Math.max(minH,Math.min(innerHeight,820)));
  win.x = clamp(win.x,0,Math.max(0,width-win.w));
  win.y = clamp(win.y,0,1200);
}
function position(key) {
  const win = current().panels[key], ref = windows.get(key);
  if (!ref || !win) return;
  ref.frame.hidden = !!(win.closed || win.min);
  ref.frame.classList.toggle('is-max',!!win.max);
  const view = $('stage');
  const rect = win.max ? {x:8,y:Math.max(0,view.scrollTop)+8,w:Math.max(1,canvasWidth()-16),h:Math.max(205,view.clientHeight-16)} : win;
  for (const key of ['x','y','w','h']) ref.frame.style.setProperty('--'+key,rect[key]+'px');
  ref.frame.style.setProperty('--z',win.z);
  ref.max.textContent = win.max ? '❐' : '□';
  ref.max.setAttribute('aria-label',(win.max ? 'Restore size of ' : 'Maximise ')+specs[key].label);
  ref.move.disabled = !!win.max;
}
function layout() {
  for (const key of windows.keys()) position(key);
  stage.style.minHeight = mobile.matches ? '' : bottom()+'px';
  const above = Object.entries(current().panels).filter(([,w])=>!w.closed&&!w.min).sort((a,b)=>b[1].z-a[1].z)[0]?.[0];
  windows.forEach((ref,key)=>ref.frame.classList.toggle('active',key===above));
}
function raise(key) {
  const ordered = Object.entries(current().panels).sort((a,b)=>a[1].z-b[1].z);
  ordered.filter(([id])=>id!==key).forEach(([,w],i)=>{w.z=i+1;});
  current().panels[key].z = ordered.length;
  layout(); save();
}
function moduleDialog(key) {
  arranging = key;
  const win = current().panels[key];
  $('arrange-title').textContent = 'Arrange '+specs[key].label;
  for (const key of ['x','y','w','h']) $('geometry').elements[key].value = Math.round(win[key]);
  $('arrange').showModal();
}
$('geometry').addEventListener('submit',event=>{
  event.preventDefault();
  const win = current().panels[arranging];
  if (!win) return;
  for (const field of ['x','y','w','h']) win[field] = $('geometry').elements[field].valueAsNumber;
  normalize(win,arranging); layout(); save(); $('arrange').close(); notice('Window arrangement saved.');
});
function drag(target,key,resize) {
  target.addEventListener('pointerdown',event=>{
    const win = current().panels[key];
    if (event.button !== 0 || event.target.closest('button') || mobile.matches || win.max) return;
    event.preventDefault(); raise(key); target.setPointerCapture(event.pointerId);
    const startX = event.clientX, startY = event.clientY, initial = {...win};
    const step = value => settings.snap && !event.altKey ? Math.round(value/12)*12 : value;
    const move = e => {
      if (e.pointerId !== event.pointerId) return;
      const dx=e.clientX-startX,dy=e.clientY-startY;
      if (resize) { win.w=step(initial.w+dx);win.h=step(initial.h+dy); }
      else { win.x=step(initial.x+dx);win.y=step(initial.y+dy); }
      normalize(win,key); position(key);
    };
    function end(e) {
      if (e.pointerId !== event.pointerId) return;
      target.removeEventListener('pointermove',move);
      target.removeEventListener('lostpointercapture',end);
      layout(); save();
    }
    target.addEventListener('pointermove',move);
    target.addEventListener('lostpointercapture',end);
  });
}
function launchButton(key) {
  const item = $('launcher').querySelector('[data-module="'+key+'"]');
  const win = current().panels[key];
  item.setAttribute('aria-pressed',String(!!win && !win.min && !win.closed));
  item.title = win?.min ? 'Restore '+specs[key].label : 'Open '+specs[key].label;
}
function hide(key, close) {
  const win = current().panels[key];
  win.min=!close;win.closed=close;
  layout(); launchButton(key); save();
  if ($('dock').hidden) $('dock-toggle').focus();
  else $('launcher').querySelector('[data-module="'+key+'"]').focus();
}
function windowFor(key) {
  if (windows.has(key)) return windows.get(key);
  const spec=specs[key], label=spec.label;
  const frame=el('section',undefined,'window');frame.setAttribute('aria-label',label);
  const head=el('div',undefined,'window-head'), heading=el('h2',label), actions=el('div',undefined,'window-actions');
  const move=button('Arrange '+label,()=>moduleDialog(key),'↔','arrangement');
  const max=button('Maximise '+label,()=>{
    const win=current().panels[key];win.max=!win.max;raise(key);
  },'□');
  actions.append(move,button('Minimise '+label,()=>hide(key,false),'–'),max,button('Close '+label,()=>hide(key,true),'×'));
  head.append(heading,actions);
  const body=el('div',undefined,'window-body'), handle=el('span',undefined,'resize');handle.setAttribute('aria-hidden','true');
  frame.append(head,body,handle);stage.append(frame);
  drag(head,key,false);drag(handle,key,true);
  body.tabIndex = 0;
  frame.addEventListener('pointerdown',()=>raise(key));
  frame.addEventListener('focusin',()=>raise(key));
  const ref={frame,body,max,move};windows.set(key,ref);
  return ref;
}
function openModule(key) {
  const space=current(), spec=specs[key], n=Object.values(space.panels).filter(w=>!w.closed).length;
  const win=space.panels[key] ??= {x:12+24*(n%6),y:12+24*(n%6),w:spec.size[0],h:spec.size[1],z:0};
  win.closed=false;win.min=false;
  normalize(win,key);
  const ref=windowFor(key);raise(key);launchButton(key);paint(key);
  ref.body.focus();
}
function showWorkspace() {
  for (const ref of windows.values()) ref.frame.remove();
  windows.clear();seed(current());
  for (const key of Object.keys(current().panels)) {
    normalize(current().panels[key],key);windowFor(key);
  }
  renderSelector();layout();for (const key in specs) launchButton(key);
  paintAll();save();
}
function renderSelector() {
  $('workspaces').replaceChildren(...Object.entries(settings.spaces).map(([id,space])=>{
    const option=el('option',space.name);option.value=id;return option;
  }));
  $('workspaces').value=settings.selected;
}
function switchTo(id) {
  if (!Object.hasOwn(settings.spaces,id)) return;
  settings.selected=id;showWorkspace();notice(current().name+' workspace opened.');
}
$('workspaces').addEventListener('change',event=>switchTo(event.target.value));
for (const [key,spec] of Object.entries(specs)) {
  const item=button(spec.label,()=>openModule(key),undefined,'launch');
  item.replaceChildren(el('span',spec.icon),el('strong',spec.label));
  item.firstElementChild.setAttribute('aria-hidden','true');item.dataset.module=key;$('launcher').append(item);
}
function toggleDock() {
  $('dock').hidden=!settings.dock;
  $('dock-toggle').setAttribute('aria-expanded',String(settings.dock));
  save();
}
$('dock-toggle').addEventListener('click',()=>{settings.dock=!settings.dock;toggleDock();});
function openSettings() {
  $('snap').checked=settings.snap;$('motion').checked=!settings.motion;
  $('edit-workspace').hidden=true;
  $('settings').querySelector('[data-workspace="delete"]').disabled=!!presets[settings.selected];
  if (!$('settings').open) $('settings').showModal();
}
$('settings-open').addEventListener('click',openSettings);
$('snap').addEventListener('change',()=>{settings.snap=$('snap').checked;save();});
$('motion').addEventListener('change',()=>{settings.motion=!$('motion').checked;applyMotion();save();});
function applyMotion(){document.body.dataset.motion=settings.motion?'on':'off';}
function workspaceAction(action) {
  if (action==='reset') {
    current().panels={};current().seeded=false;showWorkspace();notice('Default layout restored.');return;
  }
  if (action==='delete') {
    if (Object.hasOwn(presets,settings.selected)) return;
    delete settings.spaces[settings.selected];switchTo('COMMAND');notice('Custom workspace deleted.');openSettings();return;
  }
  editing=action;openSettings();$('edit-workspace').hidden=false;
  $('workspace-name').value=action==='create'?'':current().name+(action==='duplicate'?' copy':'');
  $('workspace-name').focus();$('workspace-name').select();
}
$('workspace-actions').addEventListener('click',e=>{const action=e.target.dataset.workspace;if(action)workspaceAction(action);});
$('edit-workspace').addEventListener('submit',e=>{
  e.preventDefault();
  const name=$('workspace-name').value.trim();
  if (!name || Object.entries(settings.spaces).some(([id,space])=>space.name.toLowerCase()===name.toLowerCase()&&(editing!=='rename'||id!==settings.selected))){
    notice('Enter a unique workspace name.');return;
  }
  if (editing==='rename') {current().name=name;renderSelector();save();}
  else {
    if (Object.keys(settings.spaces).length>=20) {notice('Maximum of 20 workspaces reached.');return;}
    const id='custom-'+crypto.randomUUID();
    settings.spaces[id]=editing==='duplicate'?{...structuredClone(current()),name}:makeWorkspace(name,null);
    switchTo(id);
  }
  $('edit-workspace').hidden=true;$('settings').close();
});
async function fullscreen(){
  try { if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen(); }
  catch { notice('Fullscreen is unavailable in this browser.'); }
}
$('fullscreen').addEventListener('click',fullscreen);
document.addEventListener('fullscreenchange',()=>{$('fullscreen').textContent=document.fullscreenElement?'Exit fullscreen':'Fullscreen';});
function commands() {
  return [...Object.entries(specs).map(([key,spec])=>['Open '+spec.label,()=>openModule(key)]),
    ...Object.entries(settings.spaces).map(([id,space])=>['Switch to '+space.name,()=>switchTo(id)]),
    ['Create workspace',()=>workspaceAction('create')],['Restore layout',()=>workspaceAction('reset')],
    ['Toggle fullscreen',fullscreen],['Open settings',openSettings]];
}
function filterCommands() {
  const query=$('query').value.trim().toLowerCase();
  const results=commands().filter(([label])=>label.toLowerCase().includes(query));
  $('commands').replaceChildren(...results.map(([label,act])=>button(label,()=>{$('palette').close();act();})));
  if (!results.length) $('commands').append(el('p','No matching commands.'));
}
function openPalette(){
  if ($('palette').open) return;
  $('query').value='';filterCommands();$('palette').showModal();$('query').focus();
}
$('palette-open').addEventListener('click',openPalette);
$('query').addEventListener('input',filterCommands);
$('query').addEventListener('keydown',e=>{if(e.key==='Enter')$('commands').querySelector('button')?.click();});
document.addEventListener('keydown',e=>{if ((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k') {e.preventDefault();openPalette();}});
new ResizeObserver(()=>{
  if (mobile.matches) return;
  // Clamp to the viewport at display time without corrupting the saved desktop layout on narrow screens.
  for (const [id,win] of Object.entries(current().panels)) normalize(win,id);
  layout();
}).observe($('stage'));
const missing='Unavailable';
const showTime = (time, seconds=false) => new Intl.DateTimeFormat('en-US',{
  timeZone: snapshot?.timezone ?? 'America/Chicago',hour:'numeric',minute:'2-digit',...(seconds?{second:'2-digit'}:{})
}).format(new Date(time));
const age = seconds => seconds == null ? missing : [
  Math.floor(seconds/86400) ? Math.floor(seconds/86400)+'d' : '',
  Math.floor(seconds/3600)%24+'h',Math.floor(seconds/60)%60+'m',
].filter(Boolean).join(' ');
const binary = value => value == null ? missing : (value/(1024**3)).toFixed(1)+' GiB';
function rows(container,entries) {
  const list=el('dl',undefined,'rows');
  for(const [label,value,style] of entries) {
    const row=el('div',undefined,'row');
    row.append(el('dt',label),el('dd',value??missing,style));list.append(row);
  }
  container.replaceChildren(list);
}
function infrastructure(container,data) {
  const ha = aegis?.home;
  rows(container,[['ASTRA-CORE',offline?'Stale':data?.health],['Home Assistant',offline?'Stale':ha?.status],
    ['ASTRA-2','Last route: '+(data?.intelligence?.node??'unknown')],
    ['Home integration depends on','Core → Home Assistant'],
    ['Recovery policy',aegis?.recovery??'Unknown'],['Authorized recovery targets',aegis?.authorized_recovery_targets?.toString()]]);
}
function details(label, values, open=false) {
  const element=el('details',undefined,'aegis-details');element.open=open;
  const list=el('ul');
  for(const value of values)list.append(el('li',value));
  element.append(el('summary',label),list);return element;
}
function home(container) {
  const h=aegis?.home;
  const focused=container.contains(document.activeElement);
  if(focused || (container.dataset.signature===JSON.stringify([h,offline])&&container.childNodes.length))return;
  const states=Object.fromEntries([...container.querySelectorAll('details')].map(d=>[d.firstElementChild.textContent,d.open]));
  container.dataset.signature=JSON.stringify([h,offline]);
  rows(container,[['Inventory',offline?'Stale':h?.status],['Devices',h?.devices?.toString()],['Entities',h?.entities?.toString()],['State updates',h?.status==='connected'?(h.live?'Live events':'Polling'):null],
    ['Areas',h?.area_count?.toString()],['Unavailable / unknown',h?.checked?h.unavailable_count+' / '+h.unknown_count:null],
    ['Disabled entries',h?.disabled_count?.toString()],['Refreshed',h?.checked?showTime(h.checked,true):null]]);
  const sections=[['Areas',h?.areas?.map(a=>a.name)],['Integrations',h?.integrations],
    ['Entity domains',Object.entries(h?.domains??{}).map(([name,count])=>name+' · '+count)],
    ['Unavailable entities (up to 24)',h?.unavailable]];
  for(const [name,values] of sections)if(values?.length)container.append(details(name,values,states[name]));
  const groups=new Map();
  for (const entity of h?.entity_states || []) {
    if (!groups.has(entity.domain)) groups.set(entity.domain,[]);
    groups.get(entity.domain).push(entity);
  }
  for (const [domain, entities] of groups) {
    const label=domain.replaceAll('_',' ')+' · '+entities.length;
    const group=el('details');group.open=!!states[label];group.append(el('summary',label));
    const list=el('ul');
    for (const entity of entities) {
      const attributes=Object.entries(entity.attributes).map(([name,value])=>name.replaceAll('_',' ')+' '+value).join(' · ');
      const row=el('li',[entity.name,entity.room || 'No room',entity.state,attributes].filter(Boolean).join(' · '));
      if (entity.power_control && h.status==='connected' && !offline) {
        row.append(button(entity.state==='on'?'Turn off':'Turn on',async()=>{
          const control=row.querySelector('button');control.disabled=true;
          let feedback='';
          try {
            const id=crypto.randomUUID(), action=entity.state==='on'?'off':'on';
            const result=await (await adminRequest('home/light','POST',{request_id:id,entities:[entity.id],change:{action}})).json();
            feedback='Light command '+result.status+'.';
          } catch(error) {
            if(error.status===401) openSessionDialog();
            feedback=error.message;
          } finally {
            control.disabled=false;
            const message=el('span',feedback);message.setAttribute('role','status');
            row.querySelector('[role=status]')?.remove();row.append(message);
            control.blur();
          }
        }));
      }
      list.append(row);
    }
    group.append(list);container.append(group);
  }
}
function incidents(container) {
  const h=aegis?.home;
  const status=offline?'Monitoring stale':!h||h.status==='unknown'?'Awaiting discovery':
    h.status==='unavailable'||h.status==='stale'?'Home Assistant check '+h.status:
    h.unavailable_count?h.unavailable_count+' entities reported unavailable':'No active availability observations';
  rows(container,[['Current observation',status],['Probable cause','Unconfirmed'],
    ['Recovery authorization',aegis?.recovery??'Unknown'],['Credential storage',aegis?.credential_store]]);
}
function overview(container,data) {
  rows(container,[['Core link',offline?'Offline':data?'Connected':'Unknown',offline?'warn':'tag'],
    ['Readiness',data ? (data.ready?'Ready':'Unavailable') : 'Unknown'],['Core health',offline?'Stale':data?.health],
    ['Service uptime',age(data?.uptime)],['Core version',data?.version],['Monitored subsystem','Local inference and speech'],
    ['Refreshed',lastRefresh?showTime(lastRefresh,true):'Awaiting data']]);
}
function terminals(container,data) {
  if (!data?.terminals.length) {container.replaceChildren(el('p','Awaiting terminal heartbeats.','empty'));return;}
  const list=data.terminals.map(row=>{
    const item=el('div',undefined,'terminal');
    item.append(el('b',row.name),el('span',row.profile),el('span',
      (offline?'Stale data':row.online?'Online':'Heartbeat stale')+' · '+showTime(row.seen,true),
      offline||!row.online?'terminal-meta warn':'terminal-meta tag'));
    return item;
  });
  container.replaceChildren(...list);
}
function metric(label,value,description) {
  const wrap=el('div',undefined,'metric'),line=el('span');
  line.append(el('b',label),el('strong',description ?? (value==null?missing:value.toFixed(1)+'%')));
  wrap.append(line);
  if (value!=null) {
    const progress=el('progress');progress.max=100;progress.value=value;progress.setAttribute('aria-label',label);wrap.append(progress);
  }
  return wrap;
}
function engineering(container,data){
  const t=data?.telemetry, pct=values=>values ? 100*values[0]/values[1] : null;
  const label=values=>values ? binary(values[0])+' / '+binary(values[1]) : missing;
  const panel=el('div');
  rows(panel,[['Host uptime',age(t?.uptime)],['Per-host hardware','Available in Recovery']]);
  container.replaceChildren(metric('Core CPU',t?.cpu),metric('Core memory',pct(t?.ram),label(t?.ram)),
    metric('Core storage',pct(t?.disk),label(t?.disk)),panel);
}
function mediaInfrastructure(container,data){
  const services=data?.infrastructure || [];
  const open = new Set(Array.from(container.querySelectorAll("details[open]"), item=>item.dataset.service));
  container.replaceChildren(...services.map(service=>{
    const item=el('details');
    item.dataset.service=service.id;item.open=open.has(service.id);
    item.append(el('summary',service.name+' · '+service.status+' · '+showTime(service.checked,true)));
    const diagnostics=el('div');
    rows(diagnostics,[['Authentication',service.auth],['Last successful check',service.last_success ? showTime(service.last_success,true) : missing],
               ['Last failure',service.last_failure ? showTime(service.last_failure,true) : missing],
               ['Recovery procedure',service.id+' · diagnostic only']]);
    item.append(diagnostics,...service.details.map(detail=>el('p',detail)));
    const source=recoverySnapshot?.hosts?.find(host=>host.host==='core');
    const incident=source?.incidents?.find(row=>row.service===service.id&&!row.closed);
    const maintenance=source?.services?.find(row=>row.service===service.id)?.maintenance;
    if(incident||maintenance)item.append(el('p',maintenance?'Maintenance':incident.evidence.intervention?'Administrator attention':'Active incident'));
    item.append(button('Recovery details',()=>openRecovery(service.id)));
    if(service.id!=='plex'&&(service.status==='unconfigured'||service.auth==='rejected')) item.append(button('Configure credential',()=>openVault(service.id)));
    return item;
  }));
  if (!services.length) container.append(el('p','Waiting for service checks.'));
}
function availability(value){return value===true?'Available':value===false?'Unavailable':'Unknown';}
function intelligence(container,data){
  const a=data?.intelligence;
  rows(container,[['Local provider',a?.model?'Ollama':null],['Model',a?.model||null],
    ['Last inference route',a?.node==='primary'?'ASTRA-2 · preferred':a?.node==='fallback'?'ASTRA-CORE · fallback':'Unknown'],
    ['CPU fallback',a?(a.fallback?'Configured':'Disabled'):null],['Speech engine',a?.engine],
    ['Effective voice',a?.voice],['Speech rate',a?.speed!=null?a.speed.toFixed(2)+'×':null],
    ['Recognition engine',a?.recognition],['Preferred provider availability',availability(a?.primary_available)],
    ['Fallback availability',availability(a?.fallback_available)],['Last provider error',a?.provider_failure]]);
  const recent=data?.performance || [];
  for(const stage of ['Recognition','Inference','Core response','Synthesis']){
    const samples=recent.filter(row=>row.stage===stage);
    if(!samples.length)continue;
    const latest=samples[0], mean=Math.round(samples.reduce((sum,row)=>sum+row.ms,0)/samples.length);
    const detail=el('details');
    detail.append(el('summary',stage+' · '+(latest.host??'Host unavailable')+' · '+latest.ms+' ms'));
    const body=el('div');
    const timing=latest.timings??{};
    rows(body,[['Mean',mean+' ms · '+samples.length+' samples'],['Provider',latest.provider],
      ['Tokens in / out',latest.input_tokens!=null&&latest.output_tokens!=null?latest.input_tokens+' / '+latest.output_tokens:null],
      ['Tokens per second',timing.generation_ms>0&&latest.output_tokens!=null?(latest.output_tokens*1000/timing.generation_ms).toFixed(1):null],
      ...Object.entries(timing).map(([name,value])=>[name.replace(/_ms$/,'').replaceAll('_',' '),value+' ms'])]);
    detail.append(body);container.append(detail);
  }
}
const svgNS='http://www.w3.org/2000/svg';
function shape(tag,attrs,parent){
  const node=document.createElementNS(svgNS,tag);
  for(const [name,value] of Object.entries(attrs))node.setAttribute(name,value);
  parent?.append(node);return node;
}
function neural(container,data){
  let root=container.firstElementChild;
  if (!root) {
    root=el('div',undefined,'neural');
    const svg=shape('svg',{viewBox:'0 0 200 200','aria-hidden':'true',class:'core-dial'},root);
    const lines=shape('g',{fill:'none',stroke:'#55768D','stroke-width':'.7'},svg);
    for(const radius of [38,49,63,73,86,94])shape('circle',{cx:100,cy:100,r:radius,opacity:radius%2?.62:.38},lines);
    const ticks=shape('g',{stroke:'#70869A','stroke-width':'1'},svg);
    for(let i=0;i<60;i++){
      const angle=i*Math.PI/30;
      const at=r=>[100+r*Math.cos(angle),100+r*Math.sin(angle)];
      const [x1,y1]=at(i%5===0?87:90),[x2,y2]=at(94);
      shape('line',{x1,y1,x2,y2,opacity:i%5===0?.9:.35},ticks);
    }
    const orbit=shape('g',{class:'orbit-a',fill:'none',stroke:'#57DDDA','stroke-width':'2'},svg);
    shape('circle',{cx:100,cy:100,r:78,'stroke-dasharray':'24 13 61 38 13 341'},orbit);
    const interior=shape('g',{class:'orbit-b',fill:'none',stroke:'#89D6B4','stroke-width':'1.5'},svg);
    shape('circle',{cx:100,cy:100,r:56,'stroke-dasharray':'44 17 23 55 18 195'},interior);
    const star=shape('g',{stroke:'#FFAC45',fill:'#09141A','stroke-width':'1.3'},svg);
    shape('path',{d:'M100 65 130 82 130 118 100 135 70 118 70 82Z M100 76 120 88 120 112 100 124 80 112 80 88Z','fill-rule':'evenodd'},star);
    shape('path',{d:'M86 114 100 84 114 114 M91 104H109',fill:'none','stroke-width':'3'},star);
    for(const [cx,cy] of [[100,65],[130,82],[130,118],[100,135],[70,118],[70,82]])shape('circle',{cx,cy,r:2.3,fill:'#57DDDA'},star);
    root.append(el('strong'));container.append(root);
  }
  const active=offline?'disconnected':data?.health==='degraded'?'degraded':data?.activity??'unknown';
  root.dataset.active=active;
  root.lastElementChild.textContent=({idle:'IDLE · CORE READY',speech:'SPEECH SYNTHESIS',inference:'LOCAL INFERENCE',
    disconnected:'CORE DISCONNECTED',degraded:'DEGRADED',unknown:'AWAITING CORE STATUS'})[active];
}
function events(container,data) {
  let list=container.querySelector('.events');
  if(!list){
    const tools=el('div',undefined,'tools');
    const pause=button('Pause',()=>{
      eventState.paused=!eventState.paused;pause.textContent=eventState.paused?'Resume':'Pause';paint('events');
    });
    pause.textContent=eventState.paused?'Resume':'Pause';
    const filter=el('select');filter.setAttribute('aria-label','Filter events');
    for(const type of ['all','info','warning']){
      const option=el('option',type==='all'?'All events':type);option.value=type;filter.append(option);
    }
    filter.value=eventState.filter;
    filter.addEventListener('change',()=>{eventState.filter=filter.value;paint('events');});
    tools.append(filter,pause,button('Clear display',()=>{
      eventState.cleared=Math.max(eventState.cleared,...eventState.rows.map(row=>Date.parse(row.time)));
      paint('events');
    }));
    list=el('ul',undefined,'events');container.append(tools,list);
  }
  if(!eventState.paused && data)eventState.rows=data.events;
  const visible=eventState.rows.filter(row=>Date.parse(row.time)>eventState.cleared
    && (eventState.filter==='all'||eventState.filter===row.severity));
  const signature=JSON.stringify(visible);
  if(list.dataset.signature===signature)return;
  list.dataset.signature=signature;
  list.replaceChildren(...visible.map(row=>{
    const item=el('li',undefined,'event'),stamp=el('time',showTime(row.time));
    stamp.dateTime=row.time;
    const description=row.severity+' · '+row.source+' · '+row.message;
    item.append(stamp,el('span',description,row.severity==='warning'?'warn':''),
      button('Copy',async()=>{
        try {await navigator.clipboard.writeText(row.time+' '+description);notice('Event copied.');}
        catch {notice('Clipboard access is unavailable.');}
      }));
    return item;
  }));
  if(!visible.length)list.append(el('li','No events in this view.','empty'));
}
function paint(key) {
  const ref=windows.get(key);
  if(ref&&!ref.frame.hidden)specs[key].draw(ref.body,snapshot);
}
function paintAll(){for(const key of windows.keys())paint(key);}
function stamp() {
  const now=Date.now(),zone=snapshot?.timezone??'America/Chicago';
  $('clock').textContent=showTime(now,true);$('clock').dateTime=new Date(now).toISOString();
  $('date').textContent=new Intl.DateTimeFormat('en-US',{timeZone:zone,weekday:'short',month:'short',day:'numeric',timeZoneName:'short'}).format(new Date(now));
}
async function refresh(){
  if(document.hidden||fetchPending)return;
  fetchPending=true;
  try {
    const response=await fetch('/nexus-api/status',{signal:AbortSignal.timeout(4500),cache:'no-store'});
    if(!response.ok)throw new Error('status unavailable');
    snapshot=await response.json();lastRefresh=Date.now();offline=false;
    if (Date.now()-aegisFetched>=(windows.has('home')&&!windows.get('home').frame.hidden ? 5000 : 30000) && ['infrastructure','home','incidents'].some(key=>windows.has(key)&&!windows.get(key).frame.hidden)) {
      aegisFetched=Date.now();
      fetch('/nexus-api/aegis',{signal:AbortSignal.timeout(8500),cache:'no-store'})
        .then(reply=>{if(!reply.ok)throw new Error();return reply.json();})
        .then(result=>{aegis=result;paintAll();})
        .catch(()=>{if(aegis)aegis={...aegis,home:{...aegis.home,status:'stale'}};paintAll();});
    }
  } catch {offline=true;}
  finally {fetchPending=false;}
  const link=offline?'Offline · stale data':snapshot?.health==='degraded'?'Connected · degraded':'Connected';
  if($('connection').textContent!==link)$('connection').textContent=link;
  $('connection').classList.toggle('offline',offline||snapshot?.health==='degraded');
  const warnings=snapshot?.events.filter(row=>row.severity==='warning').length;
  $('alert').textContent=offline?'Alerts unavailable':warnings?warnings+' recent warning'+(warnings===1?'':'s'):'No recent warnings';
  $('refresh').textContent=lastRefresh?'Last update '+showTime(lastRefresh,true):'No Core status received';
  paintAll();stamp();
}
document.addEventListener('visibilitychange',()=>{document.body.dataset.hidden=String(document.hidden);if(!document.hidden)refresh();});
showWorkspace();toggleDock();applyMotion();stamp();refresh();
setInterval(()=>{if(!document.hidden)stamp();},1000);
setInterval(refresh,5000);

function quickTerminal(container) {
  if (container.firstChild) return;
  const view=el('iframe',undefined,'terminal-view');
  view.title='NEXUS terminal';
  view.src='http://127.0.0.1:8767/?embedded=1';
  view.allow='clipboard-write';
  container.classList.add('terminal-window');
  container.append(view);
}
function openTerminal() { openModule('quickTerminal'); }
window.addEventListener('message',event=>{
  const ref=windows.get('quickTerminal');
  const win=current().panels.quickTerminal;
  if (!ref||!win||event.origin!=='http://127.0.0.1:8767'||event.source!==ref.body.firstChild?.contentWindow) return;
  if(event.data==='nexus-terminal-expand'){win.max=!win.max;raise('quickTerminal');}
  if(event.data==='nexus-terminal-minimize')hide('quickTerminal',false);
});
$('terminal-open').addEventListener('click',openTerminal);
document.addEventListener('keydown',event=>{
  if(event.ctrlKey&&event.code==='Backquote') {event.preventDefault();openTerminal();}
});

const adminDialog = $('admin-dialog');
const personalityForm = $('personality-editor'), documentForm = $('document-editor');
const newDocument = {title:'',category:'',tags:'',content:'',access:'family',kind:'reference',format:'text',enabled:true};
let adminPanel, personalityRecord, documentRecord, adminDirty = false, adminBusy = false, previewUrl;
const adminNotice = message => { $('admin-status').textContent = message; };
const canDiscardAdmin = () => !adminDirty || window.confirm('Discard unsaved edits?');

async function adminRequest(path, method = 'GET', data) {
  const result = await fetch('/nexus-admin/' + path, {
    method, cache:'no-store', credentials:'same-origin',
    ...(data ? {headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)} : {})
  });
  if (!result.ok) {
    const body = await result.json().catch(() => ({}));
    const error = new Error(body.error?.message || 'Core could not complete the request.');
    error.status = result.status;
    throw error;
  }
  return result;
}
async function runAdmin(action) {
  if (adminBusy) return;
  adminBusy = true;
  try { await action(); }
  catch (error) { if(error.status === 401) showLockedEditor(); adminNotice(error.message); }
  finally { adminBusy = false; }
}
function fillAdmin(form, values) {
  for (const [key, value] of Object.entries(values)) {
    const control = form.elements[key];
    if (!control) continue;
    if (control.type === 'checkbox') control.checked = value;
    else control.value = value;
  }
}
function readAdmin(form, keys) {
  return Object.fromEntries(keys.map(key => {
    const control = form.elements[key];
    return [key, control.type === 'checkbox' ? control.checked : control.type === 'number' ? control.valueAsNumber : control.value];
  }));
}
function showPersonality(data) {
  personalityRecord = data;
  const voice = personalityForm.elements.voice;
  const labels = {af_bella:'Bella (American English)',bf_emma:'Emma (British English)'};
  voice.replaceChildren(...(data.voices.length ? data.voices.map(v=>new Option(labels[v],v)) : [new Option('Core configuration','')]));
  voice.disabled = !data.voices.length;
  personalityForm.elements.speed.disabled = !data.voices.length;
  showDeviceProfiles(data);
  fillAdmin(personalityForm,data.settings);
  updateInstructionCounters();
  $('personality-rollback').disabled = data.revision < 1;
  $('admin-audit').replaceChildren(...data.audit.map(row=>el('li', [row.modified,row.action,row.target].join(' · '))));
  $('personality-panel').hidden = false;
  adminDirty = false;
  adminNotice('Saved revision ' + data.revision);
}
async function loadPersonality() { showPersonality(await (await adminRequest('personality')).json()); }
function showDocument(item) {
  documentRecord = item;
  fillAdmin(documentForm,item);
  $('document-stamp').textContent = item.id ? 'Created ' + item.created + ' · Updated ' + item.modified : '';
  $('document-delete').hidden = !item.id;
  documentForm.hidden = false;
  adminDirty = false;
  adminNotice(item.id ? 'Saved revision ' + item.revision : 'New document');
}
async function loadDocuments(selected) {
  const query = $('document-search').elements.q.value;
  const {items} = await (await adminRequest('documents?q=' + encodeURIComponent(query))).json();
  $('document-matches').replaceChildren(...items.map(item=>button(item.title,()=>{
    if (canDiscardAdmin()) showDocument(item);
  })));
  $('knowledge-panel').hidden = false;
  if (selected) {
    const item = items.find(row=>row.id === selected);
    if (item) showDocument(item);
  } else {
    adminNotice(items.length ? items.length + ' matching documents' : 'No matching documents');
  }
}
function loadAdmin() { return adminPanel === 'personality' ? loadPersonality() : adminPanel === 'adult-browser' ? loadAdultBrowser() : adminPanel === 'backup' ? loadBackup() : adminPanel === 'infrastructure-settings' ? loadInfrastructureSettings() : adminPanel === 'vault' ? loadVault() : adminPanel === 'recovery' ? loadRecovery() : adminPanel === 'media-management' ? loadMediaManagement() : loadDocuments(); }
function openAdmin(panel, title) {
  if (adminBusy) return;
  adminPanel = panel;
  $('admin-heading').textContent = title;
  adminNotice('Loading…');
  adminDialog.showModal();
  runAdmin(loadAdmin);
}
$('personality-open').onclick = () => openAdmin('personality','Personality Lab');
$('knowledge-open').onclick = () => openAdmin('knowledge','Knowledge Library');
$('adult-browser-open').onclick = () => openAdmin('adult-browser','Adult Content');
$('backup-open').onclick = () => openAdmin('backup','Backup and Restore');
let backupPoll;
async function loadBackup() {
  clearTimeout(backupPoll);
  const data = await (await adminRequest('backup')).json();
  const running = ['activating','active','deactivating'].includes(data.service.ActiveState);
  $('backup-panel').hidden = false;
  $('backup-start').disabled = running;
  $('backup-status').textContent = data.destination + ' · ' + (data.available ? 'Available' : 'Unavailable')
    + ' · ' + (running ? 'Backup in progress' : 'Last job: ' + data.service.Result)
    + ' · Last successful archive: ' + (data.last_success || 'Unknown');
  $('backup-schedule').textContent = 'Next backup: ' + (data.timer.NextElapseUSecRealtime || 'Unscheduled');
  $('backup-history').replaceChildren(...data.archives.map(archive => {
    const row = el('li', archive.name + ' · ' + new Intl.NumberFormat().format(archive.size) + ' bytes ');
    if (archive.receipt) row.append(button('Verify Backup', () => runAdmin(async () => {
      const result = await (await adminRequest('backup/verify/' + encodeURIComponent(archive.name), 'POST')).json();
      adminNotice(result.message);
    })));
    return row;
  }));
  if (running) backupPoll = setTimeout(() => {
    if (adminDialog.open && adminPanel === 'backup') runAdmin(loadBackup);
  }, 3000);
  if ($('admin-status').textContent === 'Loading…') adminNotice('');
}
$('backup-start').onclick = () => runAdmin(async () => {
  await adminRequest('backup/start', 'POST');
  adminNotice('Backup requested.');
  await loadBackup();
  if (!$('backup-start').disabled) backupPoll = setTimeout(() => {
    if (adminDialog.open && adminPanel === 'backup') runAdmin(loadBackup);
  }, 3000);
});
$('infrastructure-settings-open').onclick = () => openAdmin('infrastructure-settings','Infrastructure Settings');
async function loadInfrastructureSettings() {
  const {services} = await (await adminRequest('infrastructure')).json();
  $('infrastructure-settings-rows').replaceChildren(...services.map(service=>{
    const form=el('form'), enabled=document.createElement('input'), interval=document.createElement('input');
    enabled.type='checkbox';enabled.checked=service.enabled;
    interval.type='number';interval.min=60;interval.max=3600;interval.required=true;interval.value=service.interval;
    const enabledLabel=el('label','Enabled '), intervalLabel=el('label','Polling interval in seconds ');
    enabledLabel.append(enabled); intervalLabel.append(interval);
    const save=el('button','Save');save.type='submit';
    form.append(el('h3',service.name),el('p',service.endpoint || 'No Core endpoint configured.'),enabledLabel,intervalLabel,save);
    form.onsubmit=event=>{event.preventDefault();runAdmin(async()=>{
      await adminRequest('infrastructure/'+service.id,'PUT',{enabled:enabled.checked,interval:interval.valueAsNumber});
      adminNotice(service.name+' settings saved.');
    });};
    return form;
  }));
  $('infrastructure-settings-panel').hidden=false;
  adminNotice('');
}
let vaultSelection;
function openVault(service) {
  vaultSelection=service;
  openAdmin('vault','Credential Vault');
}
$('vault-open').onclick=()=>openVault(null);
async function loadVault(){
  const data=await (await adminRequest('vault')).json();
  if(vaultSelection) adminNotice('');
  $('vault-entries').replaceChildren(...data.services
    .filter(service=>!vaultSelection||service.id===vaultSelection)
    .map(service=>{
      const current=data.credentials.find(item=>item.service===service.id);
      const form=el('form'), method=el('select'), description=el('input');
      description.maxLength=160;description.value=current?.description || '';
      method.add(new Option('API key or access token','token'));
      if(service.id==='qbittorrent') method.add(new Option('Web UI login','login'));
      method.value=current?.kind || 'token';
      const secret=()=>{const input=el('input');input.type='password';input.autocomplete='new-password';input.maxLength=4096;return input;};
      const token=secret(), username=secret(), password=secret();
      const label=(name,control)=>{const wrapper=el('label',name+' ');wrapper.append(control);return wrapper;};
      const tokenLabel=label('New key or token',token), userLabel=label('New username',username), passwordLabel=label('New password',password);
      method.onchange=()=>{token.value=username.value=password.value='';tokenLabel.hidden=method.value!=='token';
        userLabel.hidden=passwordLabel.hidden=method.value!=='login';};
      method.onchange();
      const save=el('button','Save credential');save.type='submit';save.disabled=!data.ready;
      form.append(el('h3',service.name),el('p',service.endpoint || 'Core endpoint required'),
        el('p',current?'Credential stored · updated '+current.modified:'No credential stored'),
        label('Description',description),label('Method',method),tokenLabel,userLabel,passwordLabel,save,
        button('Test connection',()=>runAdmin(async()=>{
          const test=await (await adminRequest('vault/'+service.id+'/test','POST')).json();
          adminNotice(service.name+' · '+test.status+' · '+test.details.join(' '));
        })));
      if(current) form.append(button('Delete credential',()=>runAdmin(async()=>{
        if(!window.confirm('Delete the unused '+service.name+' credential?'))return;
        await adminRequest('vault/'+service.id,'DELETE');await loadVault();adminNotice('Credential deleted.');
      })));
      form.onsubmit=event=>{event.preventDefault();runAdmin(async()=>{
        const values={description:description.value,kind:method.value};
        if(token.value) values.token=token.value;
        if(username.value) values.username=username.value;
        if(password.value) values.password=password.value;
        token.value=username.value=password.value='';
        await adminRequest('vault/'+service.id,'PUT',values);
        await loadVault();adminNotice('Credential saved.');
      });};
      return form;
    }));
  $('vault-audit').replaceChildren(...data.audit.map(row=>el('li',[row.modified,row.action,row.target].join(' · '))));
  $('vault-panel').hidden=false;
  if(!data.ready) adminNotice('The service encryption key is unavailable.');
  else if($('admin-status').textContent==='Loading…')adminNotice('');
}
function openRecovery(service=null){
  recoverySelection=service;
  openAdmin('recovery','Recovery Management');
}
function recoveryManagement(container){
  const hosts=recoverySnapshot?.hosts || [];
  const active=hosts.flatMap(host=>host.incidents).filter(row=>!row.closed);
  rows(container,[['Watchdog records',hosts.length ? hosts.map(host=>host.host+(host.stale?' stale':' current')).join(' · ') : 'Unlock NEXUS to view'],
                  ['Active incidents',hosts.length ? String(active.length) : null],
                  ['Administrator attention',hosts.length ? String(active.filter(row=>row.evidence.intervention).length) : null]]);
  container.append(button('Manage recovery',()=>openRecovery()));
}
async function loadRecovery(){
  const data=await (await adminRequest('recovery')).json();
  recoverySnapshot=data;
  const container=$('recovery-content'), hosts=data.hosts;
  const format=value=>value ? showTime(value*1000,true) : 'Unknown';
  const incidents=hosts.flatMap(host=>host.incidents);
  const executions=hosts.flatMap(host=>host.executions.map(row=>({...row,host:host.host})));
  const active=incidents.filter(row=>!row.closed);
  const heading=el('div');
  rows(heading,[['Core health',snapshot?.health],['Active incidents',String(active.length)],
    ['Administrator attention',String(active.filter(row=>row.evidence.intervention).length)],
    ['Verified recoveries',String(executions.filter(row=>row.report.verification==='pass'&&row.report.result==='recovered').length)],
    ['Failed attempts',String(executions.filter(row=>row.attempts>0&&row.report.verification!=='pass').length)]]);
  const status=el('section');
  status.append(el('h3','Watchdogs'),heading);
  const threshold=el('input');threshold.type='number';threshold.min=2;threshold.max=10;threshold.value=data.threshold??hosts[0].threshold??3;
  const form=el('form'), label=el('label','Core consecutive-failure threshold ');
  label.append(threshold);form.append(label,el('button','Save threshold'));
  form.onsubmit=event=>{event.preventDefault();runAdmin(async()=>{
    await adminRequest('recovery/settings','PUT',{failure_threshold:threshold.valueAsNumber});
    await loadRecovery();adminNotice('Watchdog threshold saved.');
  });};
  status.append(form);
  const diskForm=el('form');
  const limits=['warning','critical','emergency'].map((name,index)=>{
    const label=el('label','Core '+name+' (%) ');
    const input=el('input');input.type='number';input.min=1;input.max=99;input.required=true;
    input.value=data.storage_thresholds?.[name]??[80,90,95][index];label.append(input);diskForm.append(label);
    return [name,input];
  });
  const save=el('button','Save Core disk thresholds');save.type='submit';diskForm.append(save);
  diskForm.onsubmit=event=>{event.preventDefault();runAdmin(async()=>{
    await adminRequest('recovery/storage-thresholds','PUT',Object.fromEntries(limits.map(([name,input])=>[name,input.valueAsNumber])));
    await loadRecovery();adminNotice('Core disk thresholds saved.');
  });};
  status.append(diskForm);
  for(const host of hosts){
    const section=el('details');section.open=true;
    section.append(el('summary',host.host+' · '+(host.stale?'Stale':'Current')+' · '+host.source));
    const monitor=el('div');
    rows(monitor,[['Last check',format(host.last_check)],['Default interval',host.interval+' s'],
                 ['Maintenance',host.services.filter(row=>data.maintenance[row.service]&&host.host==='core'||row.maintenance).map(row=>row.service).join(', ') || 'None']]);
    const disk=host.storage;
    const gib=value=>(value/1073741824).toFixed(1)+' GiB';
    rows(monitor,disk ? [
      ['Root filesystem',gib(disk.used)+' used of '+gib(disk.total)+' · '+gib(disk.available)+' available'],
      ['Disk utilization',disk.percent.toFixed(1)+'% · '+disk.severity+(disk.stale?' · Stale':'')],
      ['Observed growth',disk.growth_per_day===null?'Collecting history':gib(disk.growth_per_day)+' / day']
    ] : [['Root filesystem','Unavailable']]);
    if(disk?.history?.length){
      const history=el('details');history.append(el('summary','Storage history'));
      for(const sample of disk.history) history.append(el('p',format(sample.checked)+' · '+gib(sample.used)+' used'));
      monitor.append(history);
    }
    section.append(monitor);
    const hardware=host.hardware;
    const specs=el('div');
    rows(specs,hardware ? [
      ['Hardware sample',hardware.stale?'Stale':'Current'],['Host uptime',age(hardware.uptime)],
      ['CPU utilization',hardware.cpu==null?'Collecting baseline':hardware.cpu+'%'],
      ['Memory',gib(hardware.ram[0])+' used of '+gib(hardware.ram[1])],
      ['Swap',gib(hardware.swap[0])+' used of '+gib(hardware.swap[1])],
      ['Load averages',hardware.load.map(value=>value.toFixed(2)).join(' / ')],
      ...(host.host==='astra-2'?[
        ['GPU',hardware.gpus?.map(gpu=>gpu[0]+' · '+gpu[1]+'% · '+gpu[2]+' / '+gpu[3]+' MiB · '+gpu[4]+' °C · '+gpu[5]+' W').join('; ') || 'Unavailable'],
        ['Resident models',hardware.models?.map(model=>model.name+(model.vram!=null?' · '+gib(model.vram)+' VRAM':'')).join('; ') || (hardware.models?'None':'Unavailable')]
      ]:[])
    ] : [['Hardware','Unavailable']]);
    section.append(specs);
    for(const service of host.services){
      if(recoverySelection&&service.service!==recoverySelection)continue;
      const row=el('p',service.service+' · '+service.state+' ');
      if(host.host==='core'&&'maintenance' in service) {
        const enabled=data.maintenance[service.service] ?? Boolean(service.maintenance);
        row.append(button(enabled?'End maintenance':'Enter maintenance',()=>runAdmin(async()=>{
          await adminRequest('recovery/maintenance/'+encodeURIComponent(service.service),'PUT',{enabled:!enabled});
          await loadRecovery();adminNotice('Maintenance setting saved.');
        })));
      }
      section.append(row);
    }
    status.append(section);
  }
  const files=el('details');files.append(el('summary','FILES · local watchdog'),
    el('p',snapshot?.infrastructure?.find(row=>row.id==='qbittorrent')?.details?.[0] || 'FILES status unavailable.'),
    el('p','Maintenance and corrective operations are administered on FILES.'));
  status.append(files);
  const library=el('section');library.append(el('h3','Recovery Library'));
  const diagnostic=new Set(['plex','sonarr','radarr','prowlarr','qbittorrent','music-assistant']);
  for(const entry of data.procedures){
    if(recoverySelection&&entry.id!==recoverySelection)continue;
    const section=el('details');section.append(el('summary',entry.name));
    const facts=el('div'), latest=executions.filter(row=>row.procedure===entry.id).sort((a,b)=>b.started-a.started)[0];
    rows(facts,[['Target',entry.host],['Description',entry.description],['Known symptoms',entry.symptoms.join(' · ')],
      ['Checks',entry.checks.join(', ') || 'Local operator'],['Corrective operation',entry.action || 'Diagnostic only'],
      ['Risk and permissions',entry.risk+' · '+entry.permissions],['Last verification',entry.last_verified || 'Unverified'],
      ['Automation',entry.auto?'Eligible · '+(hosts.some(host=>host.eligible_approvals.includes(entry.id))?'locally authorized':'no new authorization'):'Diagnostic only'],
      ['Attempts and cooldown',entry.attempts+' · '+entry.cooldown+' s'],['Version',String(entry.version)],
      ['Last execution',latest?format(latest.started)+' · '+latest.report.result:'None recorded']]);
    section.append(facts);
    if(diagnostic.has(entry.id))section.append(button('Run diagnostic',()=>runAdmin(async()=>{
      const result=await (await adminRequest('recovery/diagnose/'+entry.id,'POST')).json();
      adminNotice(entry.name+' · '+result.status+' · '+result.details.join(' '));
    })));
    else section.append(el('p','Diagnostics or corrections available on the owning host.'));
    library.append(section);
  }
  const history=el('section');history.append(el('h3','Incident and recovery history'));
  const search=el('input');search.type='search';search.placeholder='Host, service, procedure or result';search.setAttribute('aria-label','Filter recovery history');
  search.value=recoverySelection || '';
  const filter=el('select');filter.setAttribute('aria-label','Incident state');
  for(const [value,name] of [['all','All history'],['active','Active incidents'],['resolved','Closed incidents'],['execution','Executions']])filter.add(new Option(name,value));
  const list=el('ul');
  function renderHistory(){
    const query=search.value.trim().toLowerCase();
    const rows=incidents.filter(row=>filter.value==='all'||(filter.value==='active'&&!row.closed)||(filter.value==='resolved'&&row.closed))
      .map(row=>[row.updated,[row.host,row.service,row.closed?'closed':'active',row.evidence.state,row.evidence.procedure,row.evidence.result,
                              row.evidence.intervention?'Administrator attention':null].filter(Boolean).join(' · ')]);
    if(['all','execution'].includes(filter.value))for(const row of executions)rows.push([row.started,[row.host,row.procedure,
      'Manual',row.report.result,'Verification: '+(row.report.verification||'none'),row.report.intervention?'Administrator attention':null].filter(Boolean).join(' · ')]);
    list.replaceChildren(...rows.sort((a,b)=>b[0]-a[0]).filter(row=>row[1].toLowerCase().includes(query)).map(row=>el('li',format(row[0])+' · '+row[1])));
    if(!list.children.length)list.append(el('li','No matching records.'));
  }
  search.oninput=filter.onchange=renderHistory;renderHistory();
  history.append(search,filter,list);
  container.replaceChildren(status,library,history);
  $('recovery-panel').hidden=false;
  if($('admin-status').textContent==='Loading…')adminNotice('');
  paintAll();
}
let mediaPage='overview', mediaOffset=0, mediaFilter='';
function mediaManagement(container,data) {
  rows(container,(data?.infrastructure||[]).filter(service=>['sonarr','radarr','prowlarr','qbittorrent'].includes(service.id))
    .map(service=>[service.name,service.status]));
  container.append(button('Manage media',()=>{mediaPage='overview';openAdmin('media-management','Media Management');}));
}
const mediaJson=async(path,method,data)=>(await adminRequest('media/'+path,method,data)).json();
function mediaList(container,title,items,describe){
  const section=el('section'),list=el('ul');
  list.replaceChildren(...items.map(item=>el('li',describe(item))));
  section.append(el('h3',title),items.length?list:el('p','No entries.'));
  container.append(section);
}
async function loadMediaManagement(){
  const content=$('media-management-content');
  $('media-management-panel').hidden=false;
  $('media-management-nav').replaceChildren(...Object.entries({
    overview:'Overview',sonarr:'TV Shows',radarr:'Movies',prowlarr:'Indexers',qbittorrent:'Downloads'
  }).map(([key,name])=>{
    const tab=button(name,()=>runAdmin(async()=>{mediaPage=key;mediaOffset=0;mediaFilter='';await loadMediaManagement();}));
    tab.setAttribute('aria-pressed',String(mediaPage===key));return tab;
  }));
  content.replaceChildren(el('p','Loading…'));
  try{
    if(mediaPage==='overview'){
      const results=await Promise.allSettled(['sonarr/library','radarr/library','qbittorrent/transfers'].map(path=>mediaJson(path)));
      content.replaceChildren();
      const summary=el('div');
      rows(summary,results.map((entry,index)=>[['TV Shows','Movies','Transfers'][index],entry.status==='fulfilled'
        ? (entry.value.counts?Object.entries(entry.value.counts).map(([name,count])=>count+' '+name).join(' · '):String(entry.value.items.length))
        : entry.reason.message]));
      content.append(summary);
      mediaList(content,'Application warnings',(snapshot?.infrastructure||[]).filter(service=>service.details.some(note=>note.startsWith('Warning:'))),
        service=>service.name+' · '+service.details.filter(note=>note.startsWith('Warning:')).join(' · '));
    } else if(mediaPage==='prowlarr'){
      const data=await mediaJson('prowlarr/indexers');
      content.replaceChildren();
      mediaList(content,'Indexers',data.indexers,row=>row.name+' · '+(row.enabled?'Enabled':'Disabled')+(row.disabled_until?' · Temporarily disabled until '+row.disabled_until:''));
      mediaList(content,'Application connections',data.applications,row=>row.name+' · '+(row.sync||'Sync mode unavailable'));
      mediaList(content,'Current warnings',(snapshot?.infrastructure||[]).find(service=>service.id==='prowlarr')?.details.filter(note=>note.startsWith('Warning:'))||[],note=>note);
    } else if(mediaPage==='qbittorrent'){
      const data=await mediaJson('qbittorrent/transfers');
      content.replaceChildren();
      mediaList(content,'Transfers',data.items,row=>[row.name,row.state,Number.isFinite(row.progress)?Math.round(row.progress*100)+'%':null,
        '↓ '+(row.down||0)+' B/s','↑ '+(row.up||0)+' B/s',Number.isFinite(row.eta)&&row.eta>=0&&row.eta<8640000?'ETA '+Math.ceil(row.eta/60)+' min':null].filter(Boolean).join(' · '));
    } else {
      await loadMediaLibrary(content,mediaPage);
    }
    if($('admin-status').textContent==='Loading…')adminNotice('');
  }catch(error){content.replaceChildren(el('p',error.message));throw error;}
}
async function loadMediaLibrary(content,key){
  const library=await mediaJson(key+'/library?q='+encodeURIComponent(mediaFilter)+'&offset='+mediaOffset);
  const form=el('form'), query=el('input');
  query.type='search';query.maxLength=100;query.value=mediaFilter;query.setAttribute('aria-label','Media title');
  const browse=el('button','Filter library');browse.type='submit';
  const lookup=button('Find new titles',()=>runAdmin(async()=>{
    if(query.value.trim().length<2){adminNotice('Enter at least two characters.');return;}
    const data=await mediaJson(key+'/lookup?q='+encodeURIComponent(query.value.trim()));
    results.replaceChildren(el('h3','Search results'));
    for(const item of data.items)results.append(mediaTitle(key,item,true));
    if(!data.items.length)results.append(el('p','No matching titles.'));
  }));
  form.append(query,browse,lookup);
  form.onsubmit=event=>{event.preventDefault();runAdmin(async()=>{mediaFilter=query.value;mediaOffset=0;await loadMediaManagement();});};
  const results=el('section');results.append(el('h3',library.total+' matching library entries'));
  for(const item of library.items)results.append(mediaTitle(key,item,false));
  content.replaceChildren(form,button('Upcoming, queue and imports',()=>runAdmin(async()=>{
    const data=await mediaJson(key+'/activity');results.replaceChildren();
    for(const [name,items] of Object.entries({Upcoming:data.upcoming,Queue:data.queue,'Recent activity':data.history}))
      mediaList(results,name,items,row=>Object.values(row).filter(Boolean).join(' · ')||'Untitled entry');
  })),button('Profiles and storage',()=>runAdmin(async()=>{
    const data=await mediaJson(key+'/settings');results.replaceChildren();
    mediaList(results,'Quality profiles',data.profiles,row=>row.name);
    mediaList(results,'Root folders',data.folders,row=>row.name+(Number.isFinite(row.free)?' · '+binary(row.free)+' free':''));
  })),results);
  if(mediaOffset>0)content.append(button('Previous page',()=>runAdmin(async()=>{mediaOffset-=50;await loadMediaManagement();})));
  if(mediaOffset+50<library.total)content.append(button('Next page',()=>runAdmin(async()=>{mediaOffset+=50;await loadMediaManagement();})));
}
function mediaTitle(key,item,isNew){
  const panel=el('details');
  panel.append(el('summary',[item.title,item.year,isNew?null:item.monitored?'Monitored':'Unmonitored',
    item.has_file===true?'File present':null].filter(Boolean).join(' · ')));
  if(item.artwork){const img=el('img');img.src=item.artwork;img.loading='lazy';img.width=70;img.alt=item.title+' poster';panel.append(img);}
  if(item.overview)panel.append(el('p',item.overview));
  if(isNew&&item.reference){
    panel.append(button('Add to library',()=>runAdmin(async()=>{
      const data=await mediaJson(key+'/settings');
      if(!data.profiles.length||!data.folders.length){adminNotice('The service has no available profile or root folder.');return;}
      const form=el('form'), profile=el('select'), folder=el('select'), monitored=el('input');
      profile.setAttribute('aria-label','Quality profile');folder.setAttribute('aria-label','Root folder');
      for(const row of data.profiles)profile.add(new Option(row.name,row.id));
      for(const row of data.folders)folder.add(new Option(row.name,row.id));
      monitored.type='checkbox';const label=el('label','Monitor this title ');label.append(monitored);
      form.append(profile,folder,label,el('button','Confirm add'));
      form.onsubmit=event=>{event.preventDefault();runAdmin(async()=>{
        if(!window.confirm('Add '+item.title+'? This action does not request an immediate search.'))return;
        await mediaJson(key+'/library','POST',{identifier:item.reference,profile:Number(profile.value),folder:Number(folder.value),
          monitored:monitored.checked,confirm:true});
        await loadMediaManagement();adminNotice('Title added.');
      });};
      panel.querySelector('form')?.remove();panel.append(form);
    })));
  }else if(!isNew){
    const toggle=(label,monitored,season)=>button(label,()=>runAdmin(async()=>{
      await mediaJson(key+'/library/'+item.id+'/monitor','PUT',{monitored,...(season===undefined?{}:{season})});
      await loadMediaManagement();adminNotice('Monitoring state updated.');
    }));
    panel.append(toggle(item.monitored?'Unmonitor title':'Monitor title',!item.monitored));
    panel.append(button('Refresh metadata',()=>runAdmin(async()=>{
      if(!window.confirm('Request a metadata refresh for '+item.title+'?'))return;
      await mediaJson(key+'/library/'+item.id+'/refresh','POST',{confirm:true});
      adminNotice('Metadata refresh requested.');
    })));
    for(const season of item.seasons)if(Number.isInteger(season.number)){
      panel.append(toggle((season.monitored?'Unmonitor':'Monitor')+' season '+season.number,!season.monitored,season.number));
    }
    if(key==='sonarr')panel.append(button('Load episodes',()=>runAdmin(async()=>{
      const data=await mediaJson('sonarr/'+item.id+'/episodes');
      panel.querySelector('[data-episodes]')?.remove();
      const list=el('ul');list.dataset.episodes='';
      for(const row of data.items){
        const li=el('li','S'+row.season+' E'+row.episode+' · '+row.title+' · '+(row.has_file?'File present':'No file')+' ');
        li.append(button(row.monitored?'Unmonitor episode':'Monitor episode',()=>runAdmin(async()=>{
          await mediaJson('sonarr/episode/'+row.id+'/monitor','PUT',{monitored:!row.monitored});
          row.monitored=!row.monitored;li.lastElementChild.textContent=row.monitored?'Unmonitor episode':'Monitor episode';
          adminNotice('Episode monitoring updated.');
        })));list.append(li);
      }
      panel.append(list);
    })));
  }
  return panel;
}
$('admin-close').onclick = () => {if (!adminBusy && canDiscardAdmin()) adminDialog.close();};
$('admin-unlock').onclick = () => openSessionDialog();
$('admin-reload').onclick = () => {if (canDiscardAdmin()) {documentForm.hidden=true; adminDirty=false; runAdmin(loadAdmin);}};
adminDialog.addEventListener('cancel', event => {if (adminBusy || !canDiscardAdmin()) event.preventDefault();});
adminDialog.addEventListener('close', () => {
  $('personality-panel').hidden = $('knowledge-panel').hidden = $('adult-browser-panel').hidden = $('backup-panel').hidden = $('infrastructure-settings-panel').hidden = $('vault-panel').hidden = $('recovery-panel').hidden = $('media-management-panel').hidden = documentForm.hidden = true;
  $('document-matches').replaceChildren();
  documentForm.reset(); personalityForm.reset();
  $('preview-answer').textContent = '';
  resetVoicePreview();
  hideEffectivePrompt();
  adminDirty = false; documentRecord = personalityRecord = undefined;
});
for (const form of [personalityForm,documentForm]) form.oninput = () => {
  adminDirty = true;
  adminNotice('Unsaved changes');
};
personalityForm.onsubmit = event => {
  event.preventDefault();
  runAdmin(async () => {
    const settings = {...personalityRecord.settings,...readAdmin(personalityForm,
      Object.keys(personalityRecord.settings).filter(key => personalityForm.elements[key]))};
    showPersonality(await (await adminRequest('personality','PUT',{revision:personalityRecord.revision,settings})).json());
  });
};
$('personality-cancel').onclick = () => showPersonality(personalityRecord);
const instructionFields = ['family','adult'];
function updateInstructionCounters() {
  for (const profile of instructionFields) {
    const field = personalityForm.elements[profile + '_instructions'];
    const count = Array.from(field.value.trim()).length;
    $(profile + '-count').textContent = count.toLocaleString() + ' / 8,000 characters';
    field.setCustomValidity(count > 8000 ? 'Use up to 8,000 characters.' : '');
  }
}
personalityForm.addEventListener('input',updateInstructionCounters);
for (const toggle of personalityForm.querySelectorAll('[data-expands]')) {
  toggle.onclick = () => {
    const expanded = toggle.getAttribute('aria-expanded') !== 'true';
    const field = personalityForm.elements[toggle.dataset.expands];
    field.rows = expanded ? 18 : 6;
    toggle.setAttribute('aria-expanded',String(expanded));
    toggle.textContent = toggle.textContent.replace(/^(Expand|Collapse)/,expanded ? 'Collapse' : 'Expand');
    field.focus();
  };
}
let permitAdult = false;
function showDeviceProfiles(data) {
  permitAdult = data.adult_allowed;
  $('adult-access').checked = permitAdult;
  $('adult-policy-status').textContent = permitAdult
    ? 'Adult assignments stay active until changed here.'
    : 'All devices are using Family-safe. Existing assignments are retained.';
  $('personality-devices').replaceChildren(...data.devices.map(device => {
    const row = el('div',undefined,'personality-device');
    const state = el('span','Active: ' + (device.active === 'adult' ? 'Adult' : 'Family-safe')
      + ' · Assigned: ' + (device.assigned === 'adult' ? 'Adult' : 'Family-safe'));
    const assign = button(device.assigned === 'adult' ? 'Assign family-safe' : 'Assign adult',() => {
      const profile = device.assigned === 'adult' ? 'family' : 'adult';
      if (profile === 'adult' && !window.confirm('Keep the adult profile active on ' + device.name + ' until reassigned?')) return;
      changeDeviceProfile(device.id, profile);
    });
    assign.disabled = !permitAdult && device.assigned === 'family';
    const prompt = button('View prompt',()=>runAdmin(async () => {
      const data = await (await adminRequest('personality/prompt/' + device.id)).json();
      $('prompt-heading').textContent = device.name + ' · ' + data.profile + ' spoken prompt';
      $('prompt-text').textContent = data.prompt;
      $('effective-prompt').hidden = false;
      $('effective-prompt').open = true;
    }));
    row.append(el('strong',device.name), state, assign, prompt);
    return row;
  }));
}
function hideEffectivePrompt() {
  $('effective-prompt').hidden = true;
  $('prompt-text').textContent = '';
}
function changeDeviceProfile(id, profile) {
  runAdmin(async () => {
    const data = await (await adminRequest('personality/devices/' + id,'PUT',{profile})).json();
    showDeviceProfiles(data);
    hideEffectivePrompt();
    adminNotice(adminDirty ? 'Device updated · personality edits unsaved' : 'Device profile updated.');
  });
}
$('adult-access').onchange = event => {
  const enabled = event.target.checked;
  event.target.checked = permitAdult;
  runAdmin(async () => {
    const data = await (await adminRequest('personality/adult','PUT',{enabled})).json();
    showDeviceProfiles(data);
    hideEffectivePrompt();
    adminNotice(enabled ? 'Adult profiles enabled. Choose which devices may use them.' : 'All devices are now family-safe.');
  });
};
$('personality-rollback').onclick = () => {
  if (!canDiscardAdmin() || !window.confirm('Restore the previous personality revision?')) return;
  runAdmin(async () => showPersonality(await (await adminRequest('personality/rollback','POST',{revision:personalityRecord.revision})).json()));
};
$('personality-preview').onsubmit = event => {
  event.preventDefault();
  runAdmin(async () => {
    adminNotice('Generating preview from saved settings…');
    const reply = await adminRequest('preview','POST',{text:event.target.elements.text.value});
    $('preview-answer').textContent = (await reply.json()).text;
    adminNotice(adminDirty ? 'Unsaved changes · preview used saved settings' : 'Preview ready');
  });
};
function resetVoicePreview() {
  const player = $('preview-audio');
  player.pause(); player.removeAttribute('src'); player.hidden = true;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = undefined;
}
$('voice-preview').onclick = () => {
  if (!$('personality-preview').reportValidity()) return;
  runAdmin(async () => {
    const reply = await adminRequest('voice-preview','POST',{text:$('personality-preview').elements.text.value});
    resetVoicePreview();
    previewUrl = URL.createObjectURL(await reply.blob());
    const player = $('preview-audio');
    player.src = previewUrl; player.hidden = false;
    await player.play().catch(()=>{});
    adminNotice('Voice preview · ' + (reply.headers.get('X-Astra-Voice') || 'Core'));
  });
};
$('document-search').onsubmit = event => {event.preventDefault(); runAdmin(() => loadDocuments());};
$('document-new').onclick = () => {if (canDiscardAdmin()) showDocument(newDocument);};
$('document-cancel').onclick = () => showDocument(documentRecord);
documentForm.onsubmit = event => {
  event.preventDefault();
  runAdmin(async () => {
    const payload = {...readAdmin(documentForm,Object.keys(newDocument)),revision:documentRecord.revision || 0};
    const reply = await adminRequest('documents/' + (documentRecord.id || 'new'),'PUT',payload);
    const {id, document: saved} = await reply.json();
    $('document-search').elements.q.value = '';
    // The PUT is authoritative. Do not leave a successful new write looking like an unsaved create.
    showDocument(saved);
    try {
      await loadDocuments(id);
      adminNotice('Document saved.');
    } catch (error) {
      if (error.status === 401) showLockedEditor();
      adminNotice('Document saved. List refresh failed: ' + error.message);
    }
  });
};
$('document-delete').onclick = () => {
  if (!documentRecord.id || !window.confirm('Delete this document permanently?')) return;
  runAdmin(async () => {
    await adminRequest('documents/' + documentRecord.id,'DELETE',{revision:documentRecord.revision});
    adminDirty = false; documentForm.hidden = true;
    await loadDocuments();
    adminNotice('Document deleted.');
  });
};

const sessionDialog = $('session-dialog');
let sessionDeadline = 0;
let sessionWasLocked = true;
function showLockedEditor() {
  sessionDeadline = 0;
  sessionWasLocked = true;
  $('admin-unlock').hidden = false;
  $('personality-panel').hidden = $('knowledge-panel').hidden = $('adult-browser-panel').hidden = $('infrastructure-settings-panel').hidden = $('backup-panel').hidden = $('vault-panel').hidden = $('recovery-panel').hidden = $('media-management-panel').hidden = true;
  $('media-management-content').replaceChildren();
  recoverySnapshot=null;
  $('recovery-content').replaceChildren();
  $('vault-entries').replaceChildren();
  hideEffectivePrompt();
  resetVoicePreview();
}
function renderSession() {
  const seconds = Math.max(0, Math.ceil((sessionDeadline-performance.now())/1000));
  if (!seconds && !sessionWasLocked) showLockedEditor();
  sessionWasLocked = !seconds;
  $('session-state').textContent = seconds
    ? 'Unlocked · ' + Math.floor(seconds/60) + ':' + String(seconds%60).padStart(2,'0')
    : 'NEXUS locked';
  $('session-toggle').textContent = seconds ? 'Lock NEXUS' : 'Unlock NEXUS';
}
function applySession(data) {
  const wasLocked = sessionWasLocked;
  sessionDeadline = data.unlocked ? performance.now()+data.remaining*1000 : 0;
  renderSession();
  $('admin-unlock').hidden = !sessionWasLocked;
  if (wasLocked && !sessionWasLocked && adminDialog.open) {
    if (adminDirty) {
      $(adminPanel+'-panel').hidden = false;
      adminNotice('Unlocked. Your edits are still here.');
    } else {
      runAdmin(loadAdmin);
    }
  }
}
let sessionSequence = 0;
async function refreshSession() {
  const seq = ++sessionSequence;
  try {
    const data = await (await adminRequest('session')).json();
    if (seq === sessionSequence) applySession(data);
  } catch {
    if (seq === sessionSequence) applySession({unlocked:false});
  }
}
function openSessionDialog() {
  $('session-error').textContent = '';
  if (!sessionDialog.open) sessionDialog.showModal();
}
$('session-cancel').onclick = () => sessionDialog.close();
sessionDialog.addEventListener('close',()=>{ $('session-form').reset(); });
$('session-form').onsubmit = async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const submit = form.querySelector('button');
  if (submit.disabled) return;
  submit.disabled = true;
  const password = form.elements.password.value;
  form.reset();
  try {
    const data = await (await adminRequest('session','POST',{password})).json();
    ++sessionSequence;
    sessionDialog.close();
    applySession(data);
  } catch (error) { $('session-error').textContent = error.message; }
  finally { submit.disabled = false; }
};
$('session-toggle').onclick = async () => {
  if (sessionWasLocked) {openSessionDialog(); return;}
  try {
    await adminRequest('session','DELETE');
    ++sessionSequence;
    applySession({unlocked:false});
  } catch (error) {notice(error.message); await refreshSession();}
};
addEventListener('beforeunload',event=>{if(adminDirty){event.preventDefault();event.returnValue='';}});
setInterval(renderSession,1000);
setInterval(refreshSession,5000);
refreshSession();

let adultCatalog;
function showAdultDevices(devices) {
  $('adult-browser-devices').replaceChildren(...devices.map(device => {
    const label = el('label',undefined,'check');
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.checked = device.enabled;
    check.onchange = () => {
      const enabled = check.checked;
      check.checked = device.enabled;
      if (enabled && !window.confirm('Enable Adult browsing on ' + device.name + '?')) return;
      runAdmin(async () => {
        const data = await (await adminRequest('adult-browser/devices/' + device.id,'PUT',{enabled})).json();
        showAdultDevices(data.devices);
        adminNotice(adminDirty ? 'Device access saved · website edits unsaved' : 'Device access saved.');
      });
    };
    label.append(check, document.createTextNode(' ' + device.name));
    return label;
  }));
}
function showAdultCatalog() {
  const rows = $('adult-browser-sites');
  rows.replaceChildren(...adultCatalog.sites.map((site,index) => {
    const row = el('div',undefined,'adult-site');
    const name = document.createElement('input'), url = document.createElement('input');
    for (const [field, key, limit] of [[name,'name',70],[url,'url',700]]) {
      field.required = true; field.maxLength = limit; field.value = site[key];
      field.setAttribute('aria-label','Website ' + (index+1) + ' ' + key);
      field.oninput = () => {site[key] = field.value; adminDirty = true; adminNotice('Unsaved changes');};
    }
    url.type = 'url';
    const check = document.createElement('input');
    check.type = 'checkbox'; check.checked = site.enabled;
    const label = el('label',undefined,'check');
    label.append(check,document.createTextNode(' Enabled'));
    check.onchange = () => {site.enabled = check.checked; adminDirty = true; adminNotice('Unsaved changes');};
    function move(target) {
      if (target<0 || target>=adultCatalog.sites.length) return;
      adultCatalog.sites.splice(target,0,...adultCatalog.sites.splice(index,1));
      adminDirty = true; adminNotice('Unsaved changes'); showAdultCatalog();
    }
    const up = button('Up',()=>move(index-1));
    const down = button('Down',()=>move(index+1));
    up.disabled = index===0;
    down.disabled = index===adultCatalog.sites.length-1;
    row.append(name,url,label,up,down,button('Remove',()=>{
      adultCatalog.sites.splice(index,1);
      adminDirty = true; adminNotice('Unsaved changes'); showAdultCatalog();
    }));
    return row;
  }));
  $('adult-browser-add').disabled = adultCatalog.sites.length >= 30;
}
async function loadAdultBrowser() {
  adultCatalog = await (await adminRequest('adult-browser')).json();
  showAdultDevices(adultCatalog.devices);
  showAdultCatalog();
  $('adult-browser-panel').hidden = false;
  adminDirty = false;
  adminNotice('Saved websites loaded.');
}
$('adult-browser-add').onclick = () => {
  adultCatalog.sites.push({id:'',name:'',url:'https://',enabled:true});
  adminDirty = true; adminNotice('Unsaved changes'); showAdultCatalog();
  $('adult-browser-sites').lastElementChild.firstElementChild.focus();
};
$('adult-browser-form').onsubmit = event => {
  event.preventDefault();
  runAdmin(async () => {
    const {revision,sites} = adultCatalog;
    adultCatalog = await (await adminRequest('adult-browser','PUT',{revision,sites})).json();
    showAdultCatalog();
    showAdultDevices(adultCatalog.devices);
    adminDirty = false;
    adminNotice('Websites saved.');
  });
};
