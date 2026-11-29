import http from "node:http";
import {spawn} from "node:child_process";
import {mkdtemp, mkdir, readFile, readdir, realpath, rm, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {basename, dirname, join} from "node:path";

const extensionRoot = "packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3";
const assets = new Map();
for (const name of await readdir(extensionRoot)) {
  assets.set(`/${name}`, await readFile(join(extensionRoot, name)));
}

const page = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="root"></div><script type="module">
import UmecPage from "/entry.js";
const baseControls = [
  {id:"temp",name:"Temperature",kind:"sensor",valueType:"number",selected:false,heartbeatSec:60,threshold:0.5,hasValue:true,errors:[]},
  {id:"setpoint",name:"Setpoint",kind:"parameter",valueType:"number",selected:true,heartbeatSec:120,threshold:1,hasValue:true,errors:[]},
  {id:"label",name:"Label",kind:"parameter",valueType:"string",selected:true,heartbeatSec:300,hasValue:true,errors:[]},
  {id:"run",name:"Run",kind:"command",valueType:"string",selected:true,hasValue:false,errors:[]}
];
window.waitFor = async (predicate, label="condition", timeout=3000) => {
  const end = performance.now() + timeout;
  while (performance.now() < end) {
    if (predicate()) return true;
    await new Promise(requestAnimationFrame);
  }
  throw Error("timeout waiting for " + label);
};
window.currentPage = null;
window.mount = async (role="admin", options={}) => {
  if (window.currentPage) window.currentPage.ref(null);
  const previous = document.querySelector("#root");
  const root = document.createElement("div");
  root.id = "root";
  previous.replaceWith(root);
  window.calls = [];
  window.deferred = {};
  let status = options.status || {platformMqttConnected:true,moduleCount:1,discoveredModuleCount:1};
  let config = options.config || {platform:{host:"iot.umec.space",provisioned:true}};
  let provisioning = options.provisioning || {state:"connected",assetUrl:"https://iot.umec.space/manager/master/assets/controller-1"};
  let modules = [{stableId:"dev-secret",name:"Boiler",model:"WB",type:"physical",published:true,online:true,errors:[]}];
  const hold = (key) => new Promise((resolve,reject) => { window.deferred[key] = {resolve,reject}; });
  const maybe = async (method,key,value) => {
    const operation = method + " " + key;
    if (options.defer === key || options.defer === operation) await hold(key);
    if (options.fail === operation) throw Error("fail");
    return value;
  };
  const api = {
    get: async (path) => {
      if (path === "/status") return maybe("GET",path,status);
      if (path === "/config") return maybe("GET",path,config);
      if (path === "/modules") return maybe("GET",path,{modules});
      if (path === "/provisioning-status") return maybe("GET",path,provisioning);
      return maybe("GET",path,{});
    },
    post: async (path,body) => {
      calls.push(["POST",path,body]);
      if (path === "/controls/query") return maybe("POST",path,{device:modules[0],controls:structuredClone(baseControls)});
      if (path === "/provisioning-start") {
        const response = await maybe("POST",path,{state:"discovering"});
        provisioning = response;
        return response;
      }
      if (path === "/provisioning-reset") {
        const response = await maybe("POST",path,{state:"unconfigured"});
        provisioning = response;
        status = {platformMqttConnected:false,moduleCount:0,discoveredModuleCount:1};
        config = {platform:{host:"iot.umec.space",provisioned:false}};
        return response;
      }
      return maybe("POST",path,{});
    },
    put: async (path,body) => {
      calls.push(["PUT",path,body]);
      if (path === "/modules") {
        const next = await maybe("PUT",path,{modules:modules.map((item) => ({...item,published:body.overrides["dev-secret"]}))});
        modules = next.modules;
        return next;
      }
      if (path === "/controls") return maybe("PUT",path,{device:modules[0],controls:structuredClone(options.savedControls || baseControls)});
      return maybe("PUT",path,{});
    }
  };
  window.currentPage = UmecPage({contractVersion:1,role,api});
  window.currentPage.ref(root);
  await waitFor(() => document.querySelector("[data-connection-state]"), "mounted UI");
};
window.setLanguage = async (language) => {
  document.querySelector('[data-language="' + language + '"]').click();
  await waitFor(() => document.querySelector('[data-language="' + language + '"]').getAttribute("aria-pressed") === "true", "language");
};
window.openControls = async (options={}) => {
  document.querySelector("[data-controls-id]").click();
  if (!options.deferred) await waitFor(() => document.querySelector('[data-control-row="temp"]'), "controls");
};
</script></body></html>`;

const stockPath = "/umec-mqtt-v3/";
let stockRole = "admin";
const server = http.createServer((request,response) => {
  if (request.url === stockPath) {
    response.setHeader("content-type", "text/html; charset=utf-8");
    response.end(assets.get("/index.html"));
    return;
  }
  if (request.url.startsWith(stockPath + "api/")) {
    const endpoint = request.url.slice(stockPath.length + "api/".length);
    const replies = {
      context: {role:stockRole},
      status: {platformMqttConnected:false},
      config: {platform:{host:"iot.umec.space",provisioned:false}},
      modules: {modules:[]},
      "provisioning-status": {state:"unconfigured"}
    };
    response.setHeader("content-type", "application/json");
    if (request.headers["x-umec-request"] !== "1" || !stockRole) {
      response.statusCode = 401;
      response.end("{}");
    } else {
      response.statusCode = Object.hasOwn(replies, endpoint) ? 200 : 404;
      response.end(JSON.stringify(replies[endpoint] ?? {}));
    }
    return;
  }
  const assetPath = request.url.startsWith(stockPath) ? request.url.slice(stockPath.length - 1) : request.url;
  if (assets.has(assetPath)) {
    response.setHeader("content-type", "text/javascript; charset=utf-8");
    response.end(assets.get(assetPath));
    return;
  }
  response.setHeader("content-type", "text/html; charset=utf-8");
  response.end(page);
}).listen(0,"127.0.0.1");
await new Promise((resolve) => server.once("listening",resolve));
const port = server.address().port;
const profile = await mkdtemp(join(tmpdir(),"wb-task103-chromium-"));
const chrome = spawn(process.env.CHROMIUM || "/opt/dev-tools/bin/chromium", [
  "--remote-debugging-port=0",
  `--user-data-dir=${profile}`,
  "--headless=new",
  "--no-sandbox",
  "--disable-gpu",
  `http://127.0.0.1:${port}`
], {stdio:"ignore"});

const bounded = async (operation,label,timeout=7000) => {
  const end = Date.now() + timeout;
  let last;
  while (Date.now() < end) {
    try { return await operation(); } catch (error) { last = error; await new Promise((resolve) => setTimeout(resolve,25)); }
  }
  throw Error(`${label}: ${last || "timeout"}`);
};
const activePort = await bounded(async () => {
  const text = await readFile(join(profile,"DevToolsActivePort"),"utf8");
  const [debugPort,path] = text.trim().split("\n");
  if (!debugPort || !path) throw Error("incomplete DevToolsActivePort");
  return {debugPort,path};
}, "Chromium DevToolsActivePort");
const target = await bounded(async () => {
  const tabs = await (await fetch(`http://127.0.0.1:${activePort.debugPort}/json`)).json();
  const pageTarget = tabs.find((item) => item.type === "page");
  if (!pageTarget) throw Error("page target missing");
  return pageTarget;
}, "Chromium page target");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve,reject) => { ws.onopen = resolve; ws.onerror = reject; });
let sequence = 0;
const pending = new Map();
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
};
const cdp = (method,params={}) => new Promise((resolve,reject) => {
  const id = ++sequence;
  pending.set(id,(message) => message.error ? reject(Error(JSON.stringify(message.error))) : resolve(message.result));
  ws.send(JSON.stringify({id,method,params}));
});
const run = async (expression) => {
  const result = await cdp("Runtime.evaluate",{expression:`(async()=>{${expression}})()`,awaitPromise:true,returnByValue:true});
  if (result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
  return result.result.value;
};
const check = async (name,body) => {
  const value = await run(body);
  if (value !== true) throw Error(`${name}: ${JSON.stringify(value)}`);
};

try {
  await bounded(async () => {
    if (!await run("return typeof window.mount === 'function'")) throw Error("harness not loaded");
  }, "browser harness");

  await check("exclusive lifecycle actions", `
    await mount();
    const connected = !!document.querySelector('[data-reset-provisioning]') && !document.querySelector('[data-connect-action]');
    await mount('admin',{status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:true}},provisioning:{state:'connected'}});
    const offline = document.querySelector('[data-connection-state]').dataset.connectionState === 'offline' && !!document.querySelector('[data-reset-provisioning]') && !document.querySelector('[data-connect-action]');
    await mount('admin',{status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:false}},provisioning:{state:'unconfigured'}});
    const disconnected = !!document.querySelector('[data-connect-action]') && !document.querySelector('[data-reset-provisioning]');
    await mount('operator',{status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:false}},provisioning:{state:'unconfigured'}});
    return connected && offline && disconnected && !document.querySelector('[data-connect-action]:not(:disabled)') && !document.querySelector('[data-reset-provisioning]');
  `);

  await check("onboarding phase progression and activation", `
    const base={status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:false}}};
    await mount('admin',{...base,provisioning:{state:'discovering'}});
    const requesting=document.querySelector('[data-flow-phase]')?.dataset.flowPhase==='requesting_code'&&document.querySelector('[aria-current=step] .umec-step-index')?.textContent==='1';
    await mount('admin',{...base,provisioning:{state:'awaiting_user',userCode:'ABCD-EFGH',activationUrl:'https://iot.umec.space/activate'}});
    const awaiting=document.querySelector('[data-flow-phase]')?.dataset.flowPhase==='awaiting_approval'&&document.querySelector('[aria-current=step] .umec-step-index')?.textContent==='2'&&document.querySelector('.umec-activation-code b')?.textContent==='ABCD-EFGH'&&new URL(document.querySelector('[data-activation-link]')?.href).searchParams.get('user_code')==='ABCD-EFGH';
    await mount('admin',{...base,provisioning:{state:'exchanging'}});
    const profile=document.querySelector('[data-flow-phase]')?.dataset.flowPhase==='profile'&&document.querySelector('[aria-current=step] .umec-step-index')?.textContent==='2';
    await mount('admin',{...base,provisioning:{state:'mqtt_connecting'}});
    const mqtt=document.querySelector('[data-flow-phase]')?.dataset.flowPhase==='mqtt'&&document.querySelector('[aria-current=step] .umec-step-index')?.textContent==='3';
    await mount('admin',{status:{platformMqttConnected:true},config:{platform:{host:'iot.umec.space',provisioned:true}},provisioning:{state:'mqtt_connecting'}});
    const inventory=document.querySelector('[data-flow-phase]')?.dataset.flowPhase==='inventory'&&document.querySelector('[aria-current=step] .umec-step-index')?.textContent==='4';
    return requesting&&awaiting&&profile&&mqtt&&inventory ? true : {requesting,awaiting,profile,mqtt,inventory,html:document.querySelector('#root')?.innerHTML.slice(0,500)};
  `);

  await check("start cancel and canonical completion", `
    const base={status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:false}},provisioning:{state:'unconfigured'}};
    await mount('admin',base);
    document.querySelector('[name=origin]').value='https://iot.umec.space';
    document.querySelector('#umec-provisioning-form').requestSubmit();
    await waitFor(()=>calls.some(x=>x[1]==='/provisioning-start'),'start');
    const start=JSON.stringify(calls.at(-1))===JSON.stringify(['POST','/provisioning-start',{origin:'https://iot.umec.space'}]);
    await mount('admin',{...base,provisioning:{state:'awaiting_user',userCode:'ABCD-EFGH',activationUrl:'https://iot.umec.space/activate'}});
    document.querySelector('[data-cancel-provisioning]').click();
    await waitFor(()=>calls.some(x=>x[1]==='/provisioning-reset'),'cancel');
    const cancel=JSON.stringify(calls.at(-1))===JSON.stringify(['POST','/provisioning-reset',{}]);
    await mount();
    const link=document.querySelector('[data-asset-link]');
    const canonical=link&&link.href==='https://iot.umec.space/manager/master/assets/controller-1';
    await mount('admin',{provisioning:{state:'connected',assetUrl:'https://evil.example/asset'}});
    return start&&cancel&&canonical&&!document.querySelector('[data-asset-link]');
  `);

  await check("publication success and failure rollback", `
    await mount();
    const toggle=document.querySelector('[data-module-id]');
    toggle.click();
    await waitFor(()=>calls.some(x=>x[0]==='PUT'&&x[1]==='/modules'),'modules PUT');
    await waitFor(()=>document.querySelector('[data-module-id]').checked===false,'toggle response');
    const success=JSON.stringify(calls[0])===JSON.stringify(['PUT','/modules',{overrides:{'dev-secret':false}}])&&document.querySelector('[role=status]')?.textContent==='Сохранено';
    await mount('admin',{fail:'PUT /modules'});
    document.querySelector('[data-module-id]').click();
    await waitFor(()=>document.querySelector('[role=alert]'),'publication error');
    const rollback=document.querySelector('[data-module-id]').checked&&document.querySelector('[role=alert]').textContent==='Ошибка запроса';
    await setLanguage('en');
    return success&&rollback&&document.querySelector('[role=alert]').textContent==='Request failed';
  `);

  await check("operator produces no mutation", `
    await mount('operator');
    document.querySelector('[data-module-id]').click();
    await openControls();
    document.querySelector('[data-save-controls]').click();
    return calls.filter(x=>x[0]==='PUT').length===0;
  `);

  await check("controls exact query save and validation", `
    await mount();
    await openControls();
    const query=calls[0];
    let row=document.querySelector('[data-control-row="temp"]');
    row.querySelector('[data-control-selected]').click();
    row=document.querySelector('[data-control-row="temp"]');
    row.querySelector('[data-threshold]').value='2.25';
    row.querySelector('[data-heartbeat]').value='45';
    document.querySelector('[data-save-controls]').click();
    await waitFor(()=>calls.some(x=>x[0]==='PUT'&&x[1]==='/controls'),'controls PUT');
    const put=calls.find(x=>x[0]==='PUT');
    const exact=JSON.stringify(query)===JSON.stringify(['POST','/controls/query',{deviceId:'dev-secret'}])&&JSON.stringify(put[2])===JSON.stringify({deviceId:'dev-secret',controls:[{id:'temp',selected:true,heartbeatSec:45,threshold:2.25},{id:'setpoint',selected:true,heartbeatSec:120,threshold:1},{id:'label',selected:true,heartbeatSec:300},{id:'run',selected:true}]});
    await mount();await openControls();
    row=document.querySelector('[data-control-row="setpoint"]');
    row.querySelector('[data-threshold]').value='NaN';row.querySelector('[data-heartbeat]').value='1.5';
    document.querySelector('[data-save-controls]').click();
    await waitFor(()=>document.querySelectorAll('[role=alert]').length===2,'validation');
    return exact&&calls.every(x=>x[0]!=='PUT');
  `);

  await check("disconnect modal focus busy failure and success", `
    await mount('admin',{defer:'/provisioning-reset'});
    document.querySelector('[data-reset-provisioning]').click();
    await waitFor(()=>document.querySelector('dialog[open]'),'dialog');
    const dialog=document.querySelector('dialog');
    const cancel=document.querySelector('[data-disconnect-cancel]');
    const confirm=document.querySelector('[data-disconnect-confirm]');
    const initial=document.activeElement===cancel;
    cancel.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',shiftKey:true,bubbles:true}));
    const backward=document.activeElement===confirm;
    confirm.click();
    await waitFor(()=>deferred['/provisioning-reset'],'busy');
    const busy=document.querySelector('[data-disconnect-confirm]').disabled&&document.querySelector('[data-disconnect-confirm]').getAttribute('aria-busy')==='true';
    deferred['/provisioning-reset'].reject(Error('fail'));
    await waitFor(()=>document.querySelector('dialog [role=alert]'),'error');
    const retained=!!document.querySelector('dialog[open]');
    document.querySelector('[data-disconnect-cancel]').click();
    await waitFor(()=>!document.querySelector('dialog'),'close');
    await mount();document.querySelector('[data-reset-provisioning]').click();document.querySelector('[data-disconnect-confirm]').click();
    await waitFor(()=>document.querySelector('[data-connect-action]'),'disconnected screen');
    return initial&&backward&&busy&&retained&&!document.querySelector('[data-reset-provisioning]');
  `);

  console.log("homeui browser behavioral tests: 7 passed");

  if (process.env.VISUAL_QA_DIR) {
    const out=process.env.VISUAL_QA_DIR;
    await mkdir(out,{recursive:true});
    const allViewports=[[320,568],[390,844],[768,1024],[1024,768],[1440,900],[1920,1080],[2560,1440],[3840,2160],[1024,1600]];
    const requested=process.env.VISUAL_VIEWPORT?.split("x").map(Number);
    const viewports=requested?.length===2&&requested.every(Number.isFinite)?[requested]:allViewports;
    const base="{status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:false}}}";
    const scenarios=[
      {name:"connected-ru-admin",setup:"await mount('admin');",expect:{view:"devices",connectionState:"connected"}},
      {name:"connected-en-operator",setup:"await mount('operator');await setLanguage('en');",expect:{view:"devices",connectionState:"connected"}},
      {name:"offline-ru-admin",setup:"await mount('admin',{status:{platformMqttConnected:false},config:{platform:{host:'iot.umec.space',provisioned:true}},provisioning:{state:'connected'}});",expect:{view:"devices",connectionState:"offline"}},
      {name:"unconfigured-ru-admin",setup:`await mount('admin',{...${base},provisioning:{state:'unconfigured'}});`,expect:{view:"onboarding",connectionState:"unconfigured"}},
      {name:"unconfigured-en-operator",setup:`await mount('operator',{...${base},provisioning:{state:'unconfigured'}});await setLanguage('en');`,expect:{view:"onboarding",connectionState:"unconfigured"}},
      {name:"awaiting-ru-admin",setup:`await mount('admin',{...${base},provisioning:{state:'awaiting_user',userCode:'ABCD-EFGH',activationUrl:'https://iot.umec.space/activate'}});`,expect:{view:"onboarding",connectionState:"connecting"}},
      {name:"profile-en-admin",setup:`await mount('admin',{...${base},provisioning:{state:'exchanging'}});await setLanguage('en');`,expect:{view:"onboarding",connectionState:"connecting"}},
      {name:"mqtt-ru-admin",setup:`await mount('admin',{...${base},provisioning:{state:'mqtt_connecting'}});`,expect:{view:"onboarding",connectionState:"connecting"}},
      {name:"inventory-en-admin",setup:"await mount('admin',{status:{platformMqttConnected:true},config:{platform:{host:'iot.umec.space',provisioned:true}},provisioning:{state:'mqtt_connecting'}});await setLanguage('en');",expect:{view:"onboarding",connectionState:"connecting"}},
      {name:"error-ru-admin",setup:`await mount('admin',{...${base},provisioning:{state:'failed',errorCode:'failed'}});`,expect:{view:"onboarding",connectionState:"error"}},
      {name:"help-en-operator",setup:"await mount('operator');document.querySelector('[data-view=help]').click();await setLanguage('en');",expect:{view:"help",connectionState:null}},
      {name:"controls-ru-admin",setup:"await mount('admin');await openControls();",expect:{view:"controls",connectionState:null}},
      {name:"controls-en-operator",setup:"await mount('operator');await openControls();await setLanguage('en');",expect:{view:"controls",connectionState:null}},
      {name:"disconnect-modal-ru",setup:"await mount('admin');document.querySelector('[data-reset-provisioning]').click();await waitFor(()=>document.querySelector('dialog[open]'),'dialog');",expect:{view:"devices",connectionState:"connected",dialog:true}}
    ];
    const report=[];
    for (const [width,height] of viewports) {
      await cdp("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile:width<768});
      for (const scenario of scenarios) {
        await run(`${scenario.setup};return true`);
        const assertions=await run(`
          const visible=[...document.querySelectorAll('button,a,input,select')].filter((element)=>element.offsetParent&&!element.disabled);
          const clippedElements=[...document.querySelectorAll('button,a,label,span,b,p,h2,h3,small')].filter((element)=>{if(!element.offsetParent||element.classList.contains('umec-visually-hidden'))return false;const style=getComputedStyle(element);return (['hidden','clip'].includes(style.overflow)||['hidden','clip'].includes(style.textOverflow))&&(element.scrollWidth>element.clientWidth+1||element.scrollHeight>element.clientHeight+1)});
          const short=visible.filter((element)=>element.getBoundingClientRect().height<44&&!element.matches('.umec-language button,input[type=checkbox]')).length;
          const dialog=document.querySelector('dialog[open]');
          if(!dialog){const first=visible[0];if(first)first.focus()}
          return {overflow:document.documentElement.scrollWidth>innerWidth,clippedText:clippedElements.length,clippedDetails:clippedElements.slice(0,5).map((element)=>({tag:element.tagName,className:element.className,text:element.textContent.slice(0,80),client:[element.clientWidth,element.clientHeight],scroll:[element.scrollWidth,element.scrollHeight]})),minActionFailures:short,focus:!!dialog||!visible[0]||document.activeElement===visible[0],view:document.querySelector('section[data-view=controls]')?'controls':document.querySelector('section[data-view=help]')?'help':document.querySelector('section[data-view=onboarding]')?'onboarding':'devices',connectionState:document.querySelector('[data-connection-state]')?.dataset.connectionState||null,dialog:!!dialog,consoleErrors:window.__consoleErrors||0};
        `);
        const semantic=Object.entries(scenario.expect).every(([key,value])=>assertions[key]===value);
        const shot=await Promise.race([
          cdp("Page.captureScreenshot",{format:"png",captureBeyondViewport:false}),
          new Promise((_,reject)=>setTimeout(()=>reject(Error(`screenshot timeout at ${width}x${height}`)),20000))
        ]);
        const filename=`${scenario.name}-${width}x${height}.png`;
        await writeFile(join(out,filename),Buffer.from(shot.data,"base64"));
        const pass=!assertions.overflow&&assertions.clippedText===0&&assertions.minActionFailures===0&&assertions.focus&&semantic;
        report.push({viewport:{width,height},scenario:scenario.name,expected:scenario.expect,assertions,screenshot:filename,pass});
      }
    }
    const summary={schemaVersion:2,productionAssets:[...assets.keys()],viewports,scenarioCount:scenarios.length,cases:report.length,passed:report.filter((item)=>item.pass).length,failed:report.filter((item)=>!item.pass).length,results:report};
    await writeFile(join(out,"REPORT.json"),JSON.stringify(summary,null,2));
    await writeFile(join(out,"REPORT"),`${summary.passed}/${summary.cases} visual and semantic DOM checks passed\n`);
    if (summary.failed) throw Error(`visual QA failures: ${summary.failed}`);
    console.log(`visual QA: ${summary.passed}/${summary.cases} passed; ${join(out,"REPORT.json")}`);
  }
  for (const role of ["admin", "operator", null]) {
    stockRole = role;
    await cdp("Page.navigate", {url:`http://127.0.0.1:${port}${stockPath}`});
    await bounded(async () => {
      const ready = await run(`
        if (!document.querySelector('#umec-integration')) return false;
        const action = document.querySelector('[data-connect-action]');
        const mounted = document.querySelector('[data-connection-state]');
        if (${role === null}) return !mounted && !!document.querySelector('a[href="/"]');
        return !!mounted && ${role === "admin" ? "!!action && !action.disabled" : "!action || action.disabled"};
      `);
      if (!ready) throw Error(`Unexpected integration page for ${role ?? "anonymous"}`);
    }, "stock HomeUI bootstrap");
  }
  console.log("Stock HomeUI entry: admin, operator and signed-out states passed");
} finally {
  const exited = chrome.exitCode === null && chrome.signalCode === null
    ? new Promise((resolve) => chrome.once("exit", resolve)) : Promise.resolve();
  await Promise.race([cdp("Browser.close").catch(() => {}), exited, new Promise((resolve) => setTimeout(resolve,1200))]);
  ws.close();
  server.close();
  if (chrome.exitCode === null && chrome.signalCode === null) chrome.kill("SIGTERM");
  await Promise.race([exited, new Promise((resolve) => setTimeout(resolve,2500))]);
  const resolved = await realpath(profile);
  if (dirname(resolved) !== await realpath(tmpdir()) || !basename(resolved).startsWith("wb-task103-chromium-")) {
    throw Error("Unexpected Chromium profile directory");
  }
  await rm(resolved,{recursive:true,force:true,maxRetries:12,retryDelay:100});
}
