import {spawn} from "node:child_process";
import {mkdir, readFile, rm, writeFile} from "node:fs/promises";
import {join} from "node:path";

const output = process.env.VISUAL_QA_DIR;
if (!output) throw Error("VISUAL_QA_DIR is required");

const viewports = [
  "320x568",
  "390x844",
  "768x1024",
  "1024x768",
  "1440x900",
  "1920x1080",
  "2560x1440",
  "3840x2160",
  "1024x1600"
];

await rm(output,{recursive:true,force:true});
await mkdir(output,{recursive:true});
const reports=[];
for (const viewport of viewports) {
  const directory=join(output,viewport);
  await mkdir(directory,{recursive:true});
  const child=spawn(process.execPath,["tests/homeui_browser_test.mjs"],{
    env:{...process.env,VISUAL_QA_DIR:directory,VISUAL_VIEWPORT:viewport},
    stdio:["ignore","pipe","pipe"]
  });
  let stdout="";
  let stderr="";
  child.stdout.on("data",(chunk)=>{stdout+=chunk;});
  child.stderr.on("data",(chunk)=>{stderr+=chunk;});
  const exitCode=await new Promise((resolve)=>child.once("exit",resolve));
  if (exitCode !== 0) throw Error(`${viewport} failed\n${stdout}${stderr}`);
  reports.push(JSON.parse(await readFile(join(directory,"REPORT.json"),"utf8")));
  process.stdout.write(`${viewport}: ${reports.at(-1).passed}/${reports.at(-1).cases}\n`);
}

const results=reports.flatMap((report)=>report.results);
const summary={
  schemaVersion:2,
  viewports,
  scenarioCount:reports[0]?.scenarioCount || 0,
  cases:results.length,
  passed:results.filter((item)=>item.pass).length,
  failed:results.filter((item)=>!item.pass).length,
  results
};
await writeFile(join(output,"REPORT.json"),JSON.stringify(summary,null,2));
await writeFile(join(output,"REPORT"),`${summary.passed}/${summary.cases} visual and semantic DOM checks passed\n`);
if (summary.failed) throw Error(`visual matrix failures: ${summary.failed}`);
console.log(`visual matrix: ${summary.passed}/${summary.cases} passed`);
