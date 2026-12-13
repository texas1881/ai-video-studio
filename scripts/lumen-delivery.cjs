const path = require('node:path');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
process.chdir(path.resolve(__dirname,'..'));
const bin = 'tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/';
const out = 'renders/AI_VIDEO_STUDIO_LUMEN.mp4';
function run(tool,args) {
  return execFileSync(path.resolve(bin+tool+'.exe'),args,{encoding:'utf8',stdio:['ignore','pipe','inherit']});
}
function check(file,final) {
  const data=JSON.parse(run('ffprobe',['-v','error','-count_frames','-select_streams','v:0','-show_entries',
    'stream=width,height,nb_read_frames,avg_frame_rate,r_frame_rate,codec_name,pix_fmt,duration:format=duration,size','-of','json',file]));
  console.log(data);
  const v=data.streams[0];
  if(v.width!==1920 || v.height!==1080 || v.avg_frame_rate!=='30/1' || v.r_frame_rate!=='30/1' ||
     Number(v.nb_read_frames)!==300 || Math.abs(Number(v.duration||data.format.duration)-10)>.001 ||
     (final && (v.codec_name!=='h264'||v.pix_fmt!=='yuv420p'))) throw Error('Unexpected video stream');
}
if (!fs.existsSync(out)) {
  const input=process.argv[2];
  if(!input) throw Error('Supply the After Effects master path.');
  check(input,false);
  run('ffmpeg',['-v','error','-xerror','-n','-i',input,'-map','0:v:0','-an','-c:v','libx264','-crf','15','-preset','medium',
    '-pix_fmt','yuv420p','-movflags','+faststart',out]);
}
check(out,true);
run('ffmpeg',['-v','error','-xerror','-i',out,'-f','null','-']);
run('ffmpeg',['-v','error','-n','-i',out,'-vf','fps=2,scale=384:216,tile=4x5','-frames:v','1','previews/LUMEN_sheet.png']);
