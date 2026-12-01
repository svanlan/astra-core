'use strict';
const $ = id => document.getElementById(id);
const panes = new Map();
const embedded=window.parent!==window;
const dashboard='http://127.0.0.1:8766';
let active, profiles = {}, unlocked = false, selectedSessions = [];
const text = message => { $('status').textContent = message; };
const button = (name, run) => {const el=document.createElement('button');el.type='button';el.textContent=name;el.onclick=run;return el;};

async function api(path, method='GET', data) {
  const response=await fetch('/api/'+path,{method,cache:'no-store',credentials:'same-origin',
    ...(data?{headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})});
  if(!response.ok)throw Object.assign(new Error('Request failed'),{status:response.status});
  return response.json();
}
function dispose() {
  for(const pane of panes.values()){pane.socket?.close();pane.resize.disconnect();pane.term.dispose();pane.host.remove();}
  panes.clear();active=null;
}
function lockScreen(message) {
  unlocked=false;dispose();$('operator').hidden=true;$('lock').hidden=true;$('auth').hidden=false;
  $('password').value='';text(message);
}
async function refresh() {
  try {
    const state=await api('status');
    if(!state.unlocked){if(unlocked)lockScreen('Terminal access locked.');else if(!state.enrolled)text('Master password enrollment is required.');return;}
    $('workspace').hidden=false;$('auth').hidden=true;$('operator').hidden=false;$('lock').hidden=false;
    unlocked=true;
    if(Object.keys(profiles).join()!==Object.keys(state.profiles).join()){
      profiles=state.profiles;
      $('profiles').replaceChildren(...Object.keys(profiles).map(name=>new Option(name,name)));
    }
    $('connect-button').disabled=!Object.keys(profiles).length;
    if(!Object.keys(profiles).length)text('No SSH targets are enrolled on the host.');
    selectedSessions=state.sessions;tabs();
  }catch{if(unlocked)lockScreen('Terminal backend unavailable. Unlock again when it returns.');}
}
function tabs() {
  const signature=JSON.stringify(selectedSessions.map(s=>[s.id,s.profile,s.live]));
  if($('sessions').dataset.signature!==signature) {
    $('sessions').dataset.signature=signature;
    $('sessions').replaceChildren(...selectedSessions.map((s,i)=>{
      const el=button(s.profile+' · '+(i+1)+(s.live?'':' · ended'),()=>select(s.id));
      el.dataset.session=s.id;
      return el;
    }));
  }
  for(const tab of $('sessions').children)tab.setAttribute('aria-current',String(tab.dataset.session===active));
}
function fit(pane) {
  if(pane.host.hidden||$('workspace').hidden||!pane.host.clientWidth||!pane.host.clientHeight)return;
  const measure=Array.from(pane.host.querySelectorAll('.xterm-char-measure-element'))
    .find(element=>element.textContent.length>0);
  const cell=measure?.getBoundingClientRect();
  const width=cell?.width/measure?.textContent.length||8.43,height=cell?.height||17;
  const cols=Math.max(2,Math.min(500,Math.floor((pane.host.clientWidth-25)/width)));
  const rows=Math.max(2,Math.min(250,Math.floor((pane.host.clientHeight-20)/height)));
  if(cols!==pane.term.cols||rows!==pane.term.rows)pane.term.resize(cols,rows);
  send(pane,{kind:'resize',cols,rows});
}
function send(pane,packet) {
  if(unlocked&&pane.socket?.readyState===WebSocket.OPEN&&pane.socket.bufferedAmount<32768)pane.socket.send(JSON.stringify(packet));
}
function attach(id,pane) {
  if(!unlocked||pane.socket&&pane.socket.readyState<2)return;
  pane.term.reset();
  const socket=new WebSocket('ws://'+location.host+'/ws/'+encodeURIComponent(id));
  socket.binaryType='arraybuffer';pane.socket=socket;
  socket.onmessage=event=>{if(unlocked&&pane.socket===socket)pane.term.write(new Uint8Array(event.data));};
  socket.onopen=()=>{if(active===id)text('Terminal attached. SSH authentication and shell status appear in its output.');fit(pane);};
  socket.onclose=event=>{
    if(!unlocked||pane.socket!==socket)return;
    if(event.code===4001)lockScreen('Terminal access locked.');
    else if(active===id)text(event.code===1000?'Session ended.':'Disconnected. Reconnect to reattach without resending input.');
  };
}
function select(id) {
  const session=selectedSessions.find(s=>s.id===id);if(!session)return;
  active=id;for(const p of panes.values())p.host.hidden=true;
  const profile=profiles[session.profile];
  $('identity').textContent=session.profile+(profile?' · '+profile.user+'@'+profile.host+' · '+profile.type:'');
  $('controls').hidden=false;$('resume').disabled=!session.live;
  let pane=panes.get(id);
  if(!pane){
    const host=document.createElement('div');host.className='pane';$('panes').append(host);
    const term=new Terminal({scrollback:1000,fontSize:14,allowProposedApi:false,
      theme:{background:'#09141a',foreground:'#e7eef1',cursor:'#57ddda'}});
    term.open(host);
    for(const code of [0,1,2,8,52])term.parser.registerOscHandler(code,()=>true);
    pane={host,term,resize:new ResizeObserver(()=>fit(pane))};
    term.onData(data=>send(pane,{kind:'input',data}));
    pane.resize.observe(host);panes.set(id,pane);
    if(session.live)attach(id,pane);
  }
  pane.host.hidden=false;fit(pane);pane.term.focus();tabs();
}
$('unlock').addEventListener('submit',async event=>{
  event.preventDefault();
  const password=$('password').value;$('password').value='';
  try{await api('unlock','POST',{password});text('Workspace unlocked.');await refresh();$('profiles').focus();}
  catch(error){text(error.status===429?'Too many attempts. Wait five minutes.':error.status===503?'Master password enrollment is required.':'Unable to unlock.');}
});
$('lock').onclick=async()=>{
  try{await api('lock','POST');lockScreen('Terminal access locked.');}
  catch{await refresh();if(unlocked)text('Lock could not be confirmed. Retry before leaving this workstation.');}
};
$('connect').addEventListener('submit',async event=>{
  event.preventDefault();
  try{const session=await api('sessions','POST',{profile:$('profiles').value});await refresh();select(session.id);}
  catch{await refresh();text('Could not open session.');}
});
$('resume').onclick=()=>{if(active)attach(active,panes.get(active));};
$('terminate').onclick=async()=>{
  if(!active||!confirm('End this terminal session?'))return;
  try{await api('sessions/'+encodeURIComponent(active),'DELETE');const pane=panes.get(active);
    pane.socket?.close();pane.resize.disconnect();pane.term.dispose();pane.host.remove();panes.delete(active);active=null;
    $('controls').hidden=true;await refresh();text('Session ended.');}
  catch{await refresh();text('Could not end session.');}
};
$('copy').onclick=async()=>{
  try{const selection=panes.get(active)?.term.getSelection();if(selection)await navigator.clipboard.writeText(selection);}
  catch{text('Clipboard access unavailable.');}
};
if(embedded){$('expand').textContent='Workspace';$('collapse').textContent='Minimise';}
$('expand').onclick=async()=>{
  if(embedded){window.parent.postMessage('nexus-terminal-expand',dashboard);return;}
  try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
  catch{text('Fullscreen unavailable.');}
};
$('collapse').onclick=()=>{if(embedded){window.parent.postMessage('nexus-terminal-minimize',dashboard);return;}const root=$('workspace');root.hidden=!root.hidden;$('collapse').textContent=root.hidden?'Expand':'Collapse';};
document.addEventListener('keydown',event=>{if(event.ctrlKey&&event.code==='Backquote'){event.preventDefault();$('collapse').click();}});
setInterval(refresh,3000);refresh();

$('rotate').addEventListener('submit',async event=>{
  event.preventDefault();
  const previous=$('previous').value,next=$('new-password').value;
  $('previous').value='';$('new-password').value='';
  try{await api('password','POST',{previous,new:next});lockScreen('Password changed. Unlock to restore your sessions.');}
  catch{text('Password change failed. Verify the current password and try again.');}
});
