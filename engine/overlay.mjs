import {bundle} from '@remotion/bundler';
import {renderFrames,selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const here=path.dirname(fileURLToPath(import.meta.url));
const inputProps=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const dir=process.argv[3];
const browserExecutable=process.env.AVS_BROWSER || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
if(!fs.existsSync(browserExecutable))throw Error('Set AVS_BROWSER to Chrome');
const serveUrl=await bundle({entryPoint:path.join(here,'titles.jsx'),publicDir:path.resolve(here,'../assets/fonts')});
const opts={serveUrl,browserExecutable,inputProps};
const composition=await selectComposition({...opts,id:'Typography'});
fs.mkdirSync(dir);
const ranges=[];
for(const {start,end} of [...inputProps.titles].sort((a,b)=>a.start-b.start)){
  const prev=ranges.at(-1);
  if(prev && start<=prev[1])prev[1]=Math.max(prev[1],end);
  else ranges.push([start,end]);
}
const stills=process.argv[4]==='--stills';
for(const [start,end] of ranges){
  const step=stills?30:1;
  const first=stills?start+15:start;
  await renderFrames({...opts,composition,concurrency:2,imageFormat:'png',outputDir:null,
    frameRange:[first,end-1],everyNthFrame:step,onStart:()=>{},onFrameUpdate:()=>{},
    onFrameBuffer:(buffer,frame)=>fs.writeFileSync(path.join(dir,`${frame}.png`),buffer,{flag:'wx'})});
  for(let f=first;f<end;f+=step) if(!fs.existsSync(path.join(dir,`${f}.png`)))throw Error(`Missing title frame ${f}`);
}
