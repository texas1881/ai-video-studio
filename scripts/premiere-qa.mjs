// Local interchange fixture and independent reference render. Never opens Premiere.
import {writeFileSync,existsSync} from 'node:fs';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
process.chdir(fileURLToPath(new URL('../',import.meta.url)));
const src=resolve('assets/Premiere_QA_120bpm.mp4');
const xml='projects/_imports/Premiere_QA_120bpm.xml', out='renders/Premiere_QA_FFmpeg_reference.mp4';
if (!existsSync(src)||existsSync(xml)||existsSync(out)) throw Error('Check input and choose unused destinations.');
const rate='<rate><timebase>30</timebase><ntsc>FALSE</ntsc></rate>';
const video=`<samplecharacteristics>${rate}<width>1920</width><height>1080</height><anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance></samplecharacteristics>`;
const audio='<samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics>';
const name='<name>Premiere_QA_120bpm.mp4</name>';
const file=`<file id="source">${name}<pathurl>${pathToFileURL(src).href.replaceAll('&','&amp;')}</pathurl>${rate}<duration>180</duration><media><video>${video}</video><audio>${audio}<channelcount>2</channelcount></audio></media></file>`;
const order=[0,120,60];
function track(type){
  return '<track>'+order.map((start,i)=>{
    const motion=i===1&&type==='video'?`<filter><effect><name>Basic Motion</name><effectid>basic</effectid><effectcategory>motion</effectcategory><effecttype>motion</effecttype><mediatype>video</mediatype><parameter><parameterid>scale</parameterid><name>Scale</name><valuemin>0</valuemin><valuemax>1000</valuemax><value>100</value>${[[120,100],[150,115],[179,100]].map(([f,s])=>`<keyframe><when>${f}</when><value>${s}</value></keyframe>`).join('')}</parameter></effect></filter>`:'';
    const links=['video','audio'].map(t=>`<link><linkclipref>${t}${i}</linkclipref><mediatype>${t}</mediatype><trackindex>1</trackindex><clipindex>${i+1}</clipindex></link>`).join('');
    return `<clipitem id="${type}${i}">${name}<duration>180</duration>${rate}<start>${60*i}</start><end>${60*i+60}</end><in>${start}</in><out>${start+60}</out>${!i&&type==='video'?file:'<file id="source"/>'}<sourcetrack><mediatype>${type}</mediatype><trackindex>1</trackindex></sourcetrack>${motion}${links}</clipitem>`;
  }).join('')+'</track>';
}
const markers=Array.from({length:12},(_,i)=>`<marker><name>Beat ${i+1}</name><in>${15*i}</in><out>-1</out></marker>`).join('');
writeFileSync(xml,`<?xml version="1.0" encoding="UTF-8"?>
<xmeml version="5"><sequence id="qa"><name>AVS QA 120 BPM</name><duration>180</duration>${rate}<media><video><format>${video}</format>${track('video')}</video><audio><numOutputChannels>2</numOutputChannels><format>${audio}</format>${track('audio')}</audio></media>${markers}</sequence></xmeml>`,{flag:'wx'});
const graph=order.map((f,i)=>`[0:v]trim=start_frame=${f}:end_frame=${f+60},setpts=PTS-STARTPTS`+
  (i===1?`,zoompan=z='1+0.15*if(lte(on,30),on/30,(59-on)/29)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1920x1080:fps=30`:'')+
  `[v${i}];[0:a]atrim=start_sample=${f*1600}:end_sample=${(f+60)*1600},asetpts=PTS-STARTPTS[a${i}]`).join(';')+';[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[v][a]';
execFileSync('tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe',['-v','error','-xerror','-n','-i',src,'-filter_complex',graph,'-map','[v]','-map','[a]','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',out]);
