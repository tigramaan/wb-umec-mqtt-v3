import http from "node:http";
import {spawn} from "node:child_process";
import {readFile, mkdir, writeFile} from "node:fs/promises";

const entry = await readFile("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js");
const page = `<!doctype html><meta charset=utf-8><div id=root></div><script type=module>
import UmecPage from '/entry.js';
const baseControls=[
 {id:'temp',stableId:'secret-temp',name:'Temperature',kind:'sensor',valueType:'number',selected:false,heartbeatSec:60,threshold:0.5,hasValue:true,errors:[]},
 {id:'setpoint',name:'Setpoint',kind:'parameter',valueType:'number',selected:true,heartbeatSec:120,threshold:1,hasValue:true,errors:[]},
 {id:'label',name:'Label',kind:'parameter',valueType:'string',selected:true,heartbeatSec:300,hasValue:true,errors:[]},
 {id:'run',name:'Run',kind:'command',valueType:'string',selected:true,hasValue:false,errors:[]}
];
window.mount=(role='admin',fail={})=>{
 const previous=document.querySelector('#root'); const root=document.createElement('div');root.id='root';previous.replaceWith(root);window.calls=[]; window.confirm=()=>true;
 const modules=[{stableId:'dev-secret',name:'Boiler',model:'WB',type:'physical',published:true,online:true,errors:[]}];
 const api={
  get:async p=>p==='/status'?(fail.__status||{platformMqttConnected:true,moduleCount:1,discoveredModuleCount:1}):p==='/config'?{platform:{host:'x',port:8883,tenant:'t',device_id:'d',tls:true,transport:'tcp',websocket_path:'/mqtt',protocol_version:'5.0'}}:p==='/modules'?{modules}:p==='/provisioning-status'?(fail.__provisioning||{state:'connected'}):{},
  post:async(p,b)=>{window.calls.push(['POST',p,b]);if(fail[p])throw Error('fail');if(p==='/controls/query')return {device:modules[0],controls:structuredClone(baseControls)};if(p==='/provisioning-reset')return {state:'unconfigured'};return{}},
  put:async(p,b)=>{window.calls.push(['PUT',p,b]);if(fail[p])throw Error('fail');if(p==='/modules')return {modules:modules.map(x=>({...x,published:b.overrides['dev-secret']}))};if(p==='/controls')return {device:modules[0],controls:structuredClone(baseControls)};return{}}
 };
 UmecPage({contractVersion:1,role,api}).ref(root); return new Promise(r=>setTimeout(r,30));
};
window.openControls=async()=>{document.querySelector('[data-controls-id]').click();await new Promise(r=>setTimeout(r,30));};
</script>`;

const server=http.createServer((req,res)=>{res.setHeader('content-type',req.url==='/entry.js'?'text/javascript':'text/html');res.end(req.url==='/entry.js'?entry:page)}).listen(0,'127.0.0.1');
await new Promise(r=>server.once('listening',r));
const port=server.address().port, debug=19000+Math.floor(Math.random()*1000);
const chrome=spawn(process.env.CHROMIUM||'/opt/dev-tools/bin/chromium',[`--remote-debugging-port=${debug}`,'--headless=new','--no-sandbox','--disable-gpu',`http://127.0.0.1:${port}`],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let target;
for(let i=0;i<50&&!target;i++){try{const tabs=await(await fetch(`http://127.0.0.1:${debug}/json`)).json();target=tabs.find(x=>x.type==='page')}catch{}await sleep(50)}
if(!target)throw Error('Chromium did not start');
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id)}};
const cdp=(method,params={})=>new Promise((r,j)=>{const id=++seq;pending.set(id,m=>m.error?j(Error(JSON.stringify(m.error))):r(m.result));ws.send(JSON.stringify({id,method,params}))});
const run=async expression=>{const x=await cdp('Runtime.evaluate',{expression:`(async()=>{${expression}})()`,awaitPromise:true,returnByValue:true});if(x.exceptionDetails)throw Error(x.exceptionDetails.text);return x.result.value};
const check=async(name,body)=>{const value=await run(body);if(value!==true)throw Error(`${name}: ${JSON.stringify(value)}`)};
try{
 for(let i=0;i<50;i++){if(await run(`return typeof window.mount==='function'`))break;await sleep(50)}
 await check('numeric sensor exact PUT',`await mount();await openControls();document.querySelector('[data-control-row="temp"] [data-control-selected]').click();const r=document.querySelector('[data-control-row="temp"]');r.querySelector('[data-threshold]').value='2.25';r.querySelector('[data-heartbeat]').value='45';document.querySelector('[data-save-controls]').click();await new Promise(r=>setTimeout(r,30));const p=calls.find(x=>x[0]==='PUT'&&x[1]==='/controls')[2];return JSON.stringify(p.controls[0])===JSON.stringify({id:'temp',selected:true,heartbeatSec:45,threshold:2.25})`);
 await check('parameter applicability and command',`await mount();await openControls();const n=document.querySelector('[data-control-row="setpoint"]'),s=document.querySelector('[data-control-row="label"]'),c=document.querySelector('[data-control-row="run"]');return !!n.querySelector('[data-threshold]')&&!!n.querySelector('[data-heartbeat]')&&!s.querySelector('[data-threshold]')&&!!s.querySelector('[data-heartbeat]')&&!c.querySelector('[data-threshold]')&&!c.querySelector('[data-heartbeat]')`);
 await check('deselect disables policy',`await mount();await openControls();document.querySelector('[data-control-row="setpoint"] [data-control-selected]').click();const r=document.querySelector('[data-control-row="setpoint"]');return r.querySelector('[data-threshold]').disabled&&r.querySelector('[data-heartbeat]').disabled`);
 await check('failed PUT retains localized edits',`await mount('admin',{'/controls':1});await openControls();const r=document.querySelector('[data-control-row="setpoint"]');r.querySelector('[data-threshold]').value='7.5';r.querySelector('[data-heartbeat]').value='777';document.querySelector('[data-save-controls]').click();await new Promise(r=>setTimeout(r,30));const q=document.querySelector('[data-control-row="setpoint"]');return q.querySelector('[data-threshold]').value==='7.5'&&q.querySelector('[data-heartbeat]').value==='777'&&document.querySelector('[role=alert]').textContent==='Ошибка запроса'`);
 await check('publication guards success failure',`await mount();document.querySelector('[data-module-id]').click();await new Promise(r=>setTimeout(r,30));const ok=calls.some(x=>x[0]==='PUT'&&x[1]==='/modules');await mount('admin',{'/modules':1});document.querySelector('[data-module-id]').click();await new Promise(r=>setTimeout(r,30));const err=document.querySelector('[role=alert]')?.textContent==='Ошибка запроса';await mount('operator');return ok&&err&&document.querySelector('[data-module-id]').disabled`);
 await check('disconnect cancel confirm busy',`await mount();window.confirm=()=>false;document.querySelector('[data-reset-provisioning]').click();await new Promise(r=>setTimeout(r,10));const cancel=!calls.some(x=>x[1]==='/provisioning-reset');window.confirm=()=>true;document.querySelector('[data-reset-provisioning]').click();const busy=document.querySelector('[data-reset-provisioning]')?.getAttribute('aria-busy')==='true';await new Promise(r=>setTimeout(r,40));return cancel&&busy&&calls.some(x=>x[1]==='/provisioning-reset')`);
 await check('connection state exclusive',`const state=()=>document.querySelectorAll('[data-connection-state]').length===1&&document.querySelector('[data-connection-state]').dataset.connectionState;await mount();const a=state();await mount('admin',{__status:{platformMqttConnected:false,platformMqttStatus:'connecting'},__provisioning:{state:'mqtt_connecting'}});const b=state();await mount('admin',{__status:{platformMqttConnected:false},__provisioning:{state:'connected'}});const c=state();await mount('admin',{__status:{platformMqttConnected:false},__provisioning:{state:'failed',errorCode:'failed'}});const d=state();return [a,b,c,d].join(',')==='connected,connecting,disconnected,error'`);
 console.log('homeui browser behavioral tests: 7 passed');
 if(process.env.VISUAL_QA_DIR){
  const out=process.env.VISUAL_QA_DIR;await mkdir(out,{recursive:true});
  const viewports=[[320,568],[390,844],[768,1024],[1024,768],[1440,900],[1920,1080],[2560,1440],[3840,2160],[1024,1600]];
  const scenarios=[
   ['main-ru-admin',`await mount('admin')`],
   ['main-en-operator',`await mount('operator');document.querySelector('[data-language="en"]').click()`],
   ['controls-ru-admin',`await mount('admin');await openControls()`],
   ['controls-en-operator',`await mount('operator');await openControls();document.querySelector('[data-language="en"]').click()`],
   ['disconnect-confirm',`await mount('admin');window.confirm=()=>{window.confirmSeen=true;return false};document.querySelector('[data-reset-provisioning]').click()`],
   ['disconnect-busy',`await mount('admin');window.confirm=()=>true;document.querySelector('[data-reset-provisioning]').click()`],
   ['connecting-loading',`await mount('admin',{__status:{platformMqttConnected:false,platformMqttStatus:'connecting'},__provisioning:{state:'mqtt_connecting'}})`],
   ['connection-error',`await mount('admin',{__status:{platformMqttConnected:false},__provisioning:{state:'failed',errorCode:'failed'}})`]
  ];
  const report=[];
  for(const [width,height] of viewports){
   await cdp('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<768});
   for(const [name,setup] of scenarios){
    await run(`${setup};await new Promise(r=>setTimeout(r,35));return true`);
    const checks=await run(`const all=[...document.querySelectorAll('button,a,input,select')].filter(x=>x.offsetParent&&!x.disabled);const clipped=[...document.querySelectorAll('button,label,span,b,p,h2,h3')].filter(x=>{if(!x.offsetParent||x.classList.contains('umec-visually-hidden'))return false;const s=getComputedStyle(x),clips=['hidden','clip'].includes(s.overflow)||['hidden','clip'].includes(s.textOverflow);return clips&&(x.scrollWidth>x.clientWidth+1||x.scrollHeight>x.clientHeight+1)}).length;const short=all.filter(x=>x.getBoundingClientRect().height<44&&!x.matches('.umec-language button,input[type=checkbox]')).length;const f=all[0];if(f)f.focus();return {scrollWidth:document.documentElement.scrollWidth,innerWidth,overflow:document.documentElement.scrollWidth>innerWidth,clippedText:clipped,minActionFailures:short,focus:!f||document.activeElement===f}`);
    const shot=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});const filename=`${name}-${width}x${height}.png`;await writeFile(`${out}/${filename}`,Buffer.from(shot.data,'base64'));
    report.push({viewport:{width,height},state:name,screenshot:filename,...checks,pass:!checks.overflow&&checks.clippedText===0&&checks.minActionFailures===0&&checks.focus});
   }
  }
  const summary={createdAt:new Date().toISOString(),cases:report.length,passed:report.filter(x=>x.pass).length,failed:report.filter(x=>!x.pass).length,results:report};
  await writeFile(`${out}/REPORT.json`,JSON.stringify(summary,null,2));await writeFile(`${out}/REPORT`,`${summary.passed}/${summary.cases} visual DOM checks passed\n`);
  if(summary.failed)throw Error(`visual QA failures: ${summary.failed}`);
  console.log(`visual QA: ${summary.passed}/${summary.cases} passed; ${out}/REPORT.json`);
 }
} finally {ws.close();chrome.kill('SIGTERM');server.close()}
