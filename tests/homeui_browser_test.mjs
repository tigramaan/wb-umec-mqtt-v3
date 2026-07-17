import http from "node:http";
import {spawn} from "node:child_process";
import {mkdtemp, mkdir, readFile, rm, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";

const entry = await readFile("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js");
const page = `<!doctype html><meta charset=utf-8><div id=root></div><script type=module>
import UmecPage from '/entry.js';
const baseControls=[
 {id:'temp',stableId:'secret-temp',name:'Temperature',kind:'sensor',valueType:'number',selected:false,heartbeatSec:60,threshold:0.5,hasValue:true,errors:[]},
 {id:'setpoint',name:'Setpoint',kind:'parameter',valueType:'number',selected:true,heartbeatSec:120,threshold:1,hasValue:true,errors:[]},
 {id:'label',name:'Label',kind:'parameter',valueType:'string',selected:true,heartbeatSec:300,hasValue:true,errors:[]},
 {id:'run',name:'Run',kind:'command',valueType:'string',selected:true,hasValue:false,errors:[]}
];
window.waitFor=async(predicate,label='condition',timeout=2500)=>{const end=performance.now()+timeout;while(performance.now()<end){if(predicate())return true;await new Promise(requestAnimationFrame)}throw Error('timeout waiting for '+label)};
window.mount=async(role='admin',options={})=>{
 const previous=document.querySelector('#root');const root=document.createElement('div');root.id='root';previous.replaceWith(root);window.calls=[];window.deferred={};
 const modules=[{stableId:'dev-secret',name:'Boiler',model:'WB',type:'physical',published:true,online:true,errors:[]}];
 const hold=key=>new Promise((resolve,reject)=>{window.deferred[key]={resolve,reject}});
 const maybe=async(method,key,value)=>{const operation=method+' '+key;if(options.defer===key||options.defer===operation)await hold(key);if(options.fail===operation)throw Error('fail');return value};
 const api={
  get:async p=>maybe('GET',p,p==='/status'?(options.status||{platformMqttConnected:true,moduleCount:1,discoveredModuleCount:1}):p==='/config'?{platform:{host:'x',port:8883,tenant:'t',device_id:'d',tls:true,transport:'tcp',websocket_path:'/mqtt',protocol_version:'5.0'}}:p==='/modules'?{modules}:p==='/provisioning-status'?(options.provisioning||{state:'connected'}):{}),
  post:async(p,b)=>{calls.push(['POST',p,b]);if(p==='/controls/query')return maybe('POST',p,{device:modules[0],controls:structuredClone(baseControls)});if(p==='/provisioning-reset')return maybe('POST',p,{state:'unconfigured'});return maybe('POST',p,{})},
  put:async(p,b)=>{calls.push(['PUT',p,b]);if(p==='/modules')return maybe('PUT',p,{modules:modules.map(x=>({...x,published:b.overrides['dev-secret']}))});if(p==='/controls')return maybe('PUT',p,{device:modules[0],controls:structuredClone(options.savedControls||baseControls)});return maybe('PUT',p,{})}
 };
 UmecPage({contractVersion:1,role,api}).ref(root);
 await waitFor(()=>document.querySelector('[data-connection-state]'),'mounted UI');
};
window.setLanguage=async language=>{document.querySelector('[data-language="'+language+'"]').click();await waitFor(()=>document.querySelector('[data-language="'+language+'"]').getAttribute('aria-pressed')==='true','language')};
window.openControls=async(options={})=>{document.querySelector('[data-controls-id]').click();if(!options.deferred)await waitFor(()=>document.querySelector('[data-control-row="temp"]'),'controls')};
</script>`;

const server=http.createServer((req,res)=>{res.setHeader('content-type',req.url==='/entry.js'?'text/javascript':'text/html');res.end(req.url==='/entry.js'?entry:page)}).listen(0,'127.0.0.1');
await new Promise(resolve=>server.once('listening',resolve));
const port=server.address().port;
const profile=await mkdtemp(join(tmpdir(),'wb-p31-chromium-'));
const chrome=spawn(process.env.CHROMIUM||'/opt/dev-tools/bin/chromium',['--remote-debugging-port=0',`--user-data-dir=${profile}`,'--headless=new','--no-sandbox','--disable-gpu',`http://127.0.0.1:${port}`],{stdio:'ignore'});
const bounded=async(fn,label,timeout=5000)=>{const end=Date.now()+timeout;let last;while(Date.now()<end){try{return await fn()}catch(error){last=error;await new Promise(resolve=>setTimeout(resolve,25))}}throw Error(`${label}: ${last||'timeout'}`)};
const activePort=await bounded(async()=>{const text=await readFile(join(profile,'DevToolsActivePort'),'utf8');const [debugPort,path]=text.trim().split('\n');if(!debugPort||!path)throw Error('incomplete DevToolsActivePort');return {debugPort,path}},'Chromium DevToolsActivePort');
const target=await bounded(async()=>{const tabs=await (await fetch(`http://127.0.0.1:${activePort.debugPort}/json`)).json();const pageTarget=tabs.find(item=>item.type==='page');if(!pageTarget)throw Error('page target missing');return pageTarget},'Chromium page target');
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject});
let seq=0;const pending=new Map();ws.onmessage=event=>{const message=JSON.parse(event.data);if(message.id&&pending.has(message.id)){pending.get(message.id)(message);pending.delete(message.id)}};
const cdp=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,message=>message.error?reject(Error(JSON.stringify(message.error))):resolve(message.result));ws.send(JSON.stringify({id,method,params}))});
const run=async expression=>{const result=await cdp('Runtime.evaluate',{expression:`(async()=>{${expression}})()`,awaitPromise:true,returnByValue:true});if(result.exceptionDetails)throw Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);return result.result.value};
const check=async(name,body)=>{const value=await run(body);if(value!==true)throw Error(`${name}: ${JSON.stringify(value)}`)};

try {
 await bounded(async()=>{if(!await run(`return typeof window.mount==='function'`))throw Error('harness not loaded')},'browser harness');
 await check('publication exact success state',`await mount();const toggle=document.querySelector('[data-module-id]');toggle.click();await waitFor(()=>calls.some(x=>x[0]==='PUT'&&x[1]==='/modules'),'modules PUT');await waitFor(()=>document.querySelector('[data-module-id]').checked===false,'toggle response');const put=calls.filter(x=>x[0]==='PUT');return put.length===1&&JSON.stringify(put[0])===JSON.stringify(['PUT','/modules',{overrides:{'dev-secret':false}}])&&document.querySelector('[role=status]')?.textContent==='Сохранено'`);
 await check('publication failure rollback localized',`await mount('admin',{fail:'PUT /modules'});document.querySelector('[data-module-id]').click();await waitFor(()=>document.querySelector('[role=alert]'),'publication error');const ru=document.querySelector('[role=alert]').textContent==='Ошибка запроса'&&document.querySelector('[data-module-id]').checked;await setLanguage('en');return ru&&document.querySelector('[role=alert]').textContent==='Request failed'&&document.querySelector('[data-module-id]').checked`);
 await check('operator produces no mutation PUT',`await mount('operator');document.querySelector('[data-module-id]').click();await openControls();document.querySelector('[data-save-controls]').click();return calls.filter(x=>x[0]==='PUT'&&(x[1]==='/modules'||x[1]==='/controls')).length===0`);
 await check('controls exact query edit PUT and success reflection',`await mount();await openControls();const query=calls[0];const row=document.querySelector('[data-control-row="temp"]');row.querySelector('[data-control-selected]').click();document.querySelector('[data-control-row="temp"] [data-threshold]').value='2.25';document.querySelector('[data-control-row="temp"] [data-heartbeat]').value='45';document.querySelector('[data-save-controls]').click();await waitFor(()=>calls.some(x=>x[0]==='PUT'&&x[1]==='/controls'),'controls PUT');await waitFor(()=>document.querySelector('[role=status]')?.textContent==='Сохранено','saved');const put=calls.find(x=>x[0]==='PUT');return JSON.stringify(query)===JSON.stringify(['POST','/controls/query',{deviceId:'dev-secret'}])&&JSON.stringify(put[2])===JSON.stringify({deviceId:'dev-secret',controls:[{id:'temp',selected:true,heartbeatSec:45,threshold:2.25},{id:'setpoint',selected:true,heartbeatSec:120,threshold:1},{id:'label',selected:true,heartbeatSec:300},{id:'run',selected:true}]})&&document.querySelector('[data-control-row="temp"] [data-threshold]').value==='0.5'`);
 await check('controls failure preserves edit and EN error',`await mount('admin',{fail:'PUT /controls'});await openControls();const row=document.querySelector('[data-control-row="setpoint"]');row.querySelector('[data-threshold]').value='7.5';row.querySelector('[data-heartbeat]').value='777';document.querySelector('[data-save-controls]').click();await waitFor(()=>document.querySelector('[role=alert]'),'controls error');await setLanguage('en');const q=document.querySelector('[data-control-row="setpoint"]');return q.querySelector('[data-threshold]').value==='7.5'&&q.querySelector('[data-heartbeat]').value==='777'&&document.querySelector('[role=alert]').textContent==='Request failed'`);
 await check('invalid threshold heartbeat block PUT RU EN',`await mount();await openControls();let r=document.querySelector('[data-control-row="setpoint"]');r.querySelector('[data-threshold]').value='NaN';r.querySelector('[data-heartbeat]').value='1.5';document.querySelector('[data-save-controls]').click();await waitFor(()=>document.querySelectorAll('[role=alert]').length===2,'RU validation');const ru=[...document.querySelectorAll('[role=alert]')].map(x=>x.textContent).join('|').includes('Введите');const none=calls.every(x=>x[0]!=='PUT');await setLanguage('en');const en=[...document.querySelectorAll('[role=alert]')].map(x=>x.textContent).join('|');return ru&&none&&en.includes('finite number')&&en.includes('whole number')&&calls.every(x=>JSON.stringify(x).includes('NaN')===false)`);
 await check('disconnect modal cancel escape',`await mount();document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('[role=dialog]'),'dialog');const a=document.activeElement===document.querySelector('[data-disconnect-cancel]')&&document.querySelector('[role=dialog]').getAttribute('aria-modal')==='true';document.querySelector('[data-disconnect-cancel]').click();await waitFor(()=>!document.querySelector('[role=dialog]'),'cancel');document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('[role=dialog]'),'dialog again');document.querySelector('[role=dialog]').dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));await waitFor(()=>!document.querySelector('[role=dialog]'),'escape');return a&&calls.every(x=>x[1]!=='/provisioning-reset')`);
 await check('disconnect deferred busy failure retained',`await mount('admin',{defer:'/provisioning-reset'});document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('[role=dialog]'),'dialog');document.querySelector('[data-disconnect-confirm]').click();await waitFor(()=>deferred['/provisioning-reset'],'deferred POST');const exact=JSON.stringify(calls.at(-1))===JSON.stringify(['POST','/provisioning-reset',{}]);const busy=document.querySelector('[data-disconnect-confirm]').disabled&&document.querySelector('[data-disconnect-confirm]').getAttribute('aria-busy')==='true'&&document.querySelector('[data-disconnect-cancel]').disabled;deferred['/provisioning-reset'].reject(Error('fail'));await waitFor(()=>document.querySelector('[role=dialog] [role=alert]'),'retained error');return exact&&busy&&document.querySelector('[role=dialog]')&&document.querySelector('[role=alert]').textContent==='Ошибка запроса'`);
 await check('disconnect success closes',`await mount();document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('[role=dialog]'),'dialog');document.querySelector('[data-disconnect-confirm]').click();await waitFor(()=>calls.some(x=>x[1]==='/provisioning-reset'),'reset POST');await waitFor(()=>!document.querySelector('[role=dialog]'),'success close');return JSON.stringify(calls.find(x=>x[1]==='/provisioning-reset'))===JSON.stringify(['POST','/provisioning-reset',{}])`);
 await check('four exclusive connection states',`const one=expected=>document.querySelectorAll('[data-connection-state]').length===1&&document.querySelector('[data-connection-state]').dataset.connectionState===expected;await mount();const a=one('connected');await mount('admin',{status:{platformMqttConnected:false,platformMqttStatus:'connecting'},provisioning:{state:'mqtt_connecting'}});const b=one('connecting');await mount('admin',{status:{platformMqttConnected:false},provisioning:{state:'connected'}});const c=one('disconnected');await mount('admin',{status:{platformMqttConnected:false},provisioning:{state:'failed',errorCode:'failed'}});return a&&b&&c&&one('error')`);
 console.log('homeui browser behavioral tests: 10 passed');

 if(process.env.VISUAL_QA_DIR){
  const out=process.env.VISUAL_QA_DIR;await mkdir(out,{recursive:true});
  const viewports=[[320,568],[390,844],[768,1024],[1024,768],[1440,900],[1920,1080],[2560,1440],[3840,2160],[1024,1600]];
  const languages=['ru','en'],roles=['admin','operator'];
  const states={connected:`{}`,connecting:`{status:{platformMqttConnected:false,platformMqttStatus:'connecting'},provisioning:{state:'mqtt_connecting'}}`,disconnected:`{status:{platformMqttConnected:false},provisioning:{state:'connected'}}`,error:`{status:{platformMqttConnected:false},provisioning:{state:'failed',errorCode:'failed'}}`};
  const scenarios=[];
  for(const language of languages)for(const role of roles)for(const [state,options] of Object.entries(states))scenarios.push({name:`main-${state}-${language}-${role}`,language,role,applicableRoles:['admin','operator'],setup:`await mount('${role}',${options});await setLanguage('${language}')`,expect:{view:'main',connectionState:state,dialog:false}});
  for(const language of languages)for(const role of roles)scenarios.push({name:`controls-${language}-${role}`,language,role,applicableRoles:['admin','operator'],setup:`await mount('${role}');await openControls();await setLanguage('${language}')`,expect:{view:'controls',connectionState:null,dialog:false}});
  for(const language of languages){
   scenarios.push({name:`disconnect-modal-${language}-admin`,language,role:'admin',applicableRoles:['admin'],setup:`await mount('admin');await setLanguage('${language}');document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('[role=dialog]'),'modal')`,expect:{view:'main',connectionState:'connected',dialog:true,busy:false}});
   scenarios.push({name:`disconnect-busy-${language}-admin`,language,role:'admin',applicableRoles:['admin'],setup:`await mount('admin',{defer:'/provisioning-reset'});await setLanguage('${language}');document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('[role=dialog]'),'modal');document.querySelector('[data-disconnect-confirm]').click();await waitFor(()=>deferred['/provisioning-reset'],'busy')`,expect:{view:'main',connectionState:'connected',dialog:true,busy:true}});
  }
  for(const language of languages)for(const role of roles){
   scenarios.push({name:`controls-loading-${language}-${role}`,language,role,applicableRoles:['admin','operator'],setup:`await mount('${role}',{defer:'/controls/query'});document.querySelector('[data-controls-id]').click();await waitFor(()=>deferred['/controls/query'],'loading DOM');await setLanguage('${language}')`,expect:{view:'controls',loading:true,dialog:false}});
   scenarios.push({name:`controls-error-${language}-${role}`,language,role,applicableRoles:['admin','operator'],setup:`await mount('${role}',{fail:'POST /controls/query'});document.querySelector('[data-controls-id]').click();await waitFor(()=>document.querySelector('[role=alert]'),'error DOM');await setLanguage('${language}')`,expect:{view:'controls',error:true,dialog:false}});
  }
  const report=[];
  for(const [width,height] of viewports){
   await cdp('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<768});
   for(const scenario of scenarios){
    await run(`${scenario.setup};return true`);
    const assertions=await run(`const all=[...document.querySelectorAll('button,a,input,select')].filter(x=>x.offsetParent&&!x.disabled);const clipped=[...document.querySelectorAll('button,label,span,b,p,h2,h3')].filter(x=>{if(!x.offsetParent||x.classList.contains('umec-visually-hidden'))return false;const s=getComputedStyle(x);return (['hidden','clip'].includes(s.overflow)||['hidden','clip'].includes(s.textOverflow))&&(x.scrollWidth>x.clientWidth+1||x.scrollHeight>x.clientHeight+1)}).length;const short=all.filter(x=>x.getBoundingClientRect().height<44&&!x.matches('.umec-language button,input[type=checkbox]')).length;const f=all[0];if(f)f.focus();const mutation='[data-module-id]:not(:disabled),[data-save-controls]:not(:disabled),[data-disconnect-confirm]:not(:disabled)';return {overflow:document.documentElement.scrollWidth>innerWidth,clippedText:clipped,minActionFailures:short,focus:!f||document.activeElement===f,language:document.querySelector('[data-language="en"]')?.getAttribute('aria-pressed')==='true'?'en':'ru',roleMutationEnabled:!!document.querySelector(mutation),view:document.querySelector('[data-back]')?'controls':'main',connectionState:document.querySelector('[data-connection-state]')?.dataset.connectionState||null,dialog:!!document.querySelector('[role=dialog]'),busy:document.querySelector('[data-disconnect-confirm]')?.getAttribute('aria-busy')==='true',loading:[...document.querySelectorAll('[role=status]')].some(x=>['Загрузка','Loading'].includes(x.textContent)),error:!!document.querySelector('[role=alert]')}`);
    const semantic=Object.entries(scenario.expect).every(([key,value])=>assertions[key]===value)&&assertions.language===scenario.language&&(scenario.role==='admin'||!assertions.roleMutationEnabled);
    const shot=await cdp('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});const filename=`${scenario.name}-${width}x${height}.png`;await writeFile(`${out}/${filename}`,Buffer.from(shot.data,'base64'));
    const pass=!assertions.overflow&&assertions.clippedText===0&&assertions.minActionFailures===0&&assertions.focus&&semantic;
    report.push({viewport:{width,height},scenario:scenario.name,language:scenario.language,role:scenario.role,applicableRoles:scenario.applicableRoles,expected:scenario.expect,assertions,screenshot:filename,pass});
   }
  }
  const summary={schemaVersion:1,productionEntry:'packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js',viewports,scenarioCount:scenarios.length,cases:report.length,passed:report.filter(x=>x.pass).length,failed:report.filter(x=>!x.pass).length,results:report};
  await writeFile(`${out}/REPORT.json`,JSON.stringify(summary,null,2));await writeFile(`${out}/REPORT`,`${summary.passed}/${summary.cases} visual and semantic DOM checks passed\n`);
  if(summary.failed)throw Error(`visual QA failures: ${summary.failed}`);
  console.log(`visual QA: ${summary.passed}/${summary.cases} passed; ${out}/REPORT.json`);
 }
} finally {
 ws.close();server.close();
 const exited=new Promise(resolve=>chrome.once('exit',resolve));chrome.kill('SIGTERM');
 await Promise.race([exited,new Promise(resolve=>setTimeout(resolve,2000))]);
 await rm(profile,{recursive:true,force:true,maxRetries:4,retryDelay:50});
}
