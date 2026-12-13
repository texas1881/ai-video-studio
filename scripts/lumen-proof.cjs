const fs=require('node:fs'),http=require('node:http'),path=require('node:path'),{spawn}=require('node:child_process');
process.chdir(path.resolve(__dirname,'..'));
const full=process.argv.includes('--all');
const frames=full?Array.from({length:300},(_,i)=>i):[42,91,136,208,266];
const source=fs.readFileSync('scripts/lumen-proof.html','utf8').replace('FRAMES',JSON.stringify(frames));
const profile=fs.mkdtempSync(path.resolve('cache','lumen-proof-'));
const token=require('node:crypto').randomBytes(16).toString('hex');
let index=0,browser,encoder;
if(full)encoder=spawn('tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe',['-v','error','-n','-framerate','30','-f','image2pipe','-i','pipe:0','-c:v','libx264','-pix_fmt','yuv420p','-crf','15','-movflags','+faststart','renders/LUMEN_motion_proof.mp4'],{stdio:['pipe','inherit','inherit']});
const server=http.createServer((req,res)=>{
if(req.url==='/'+token)return res.end(source.replace('/FRAME/',`/${token}/`));
if(req.method!=='POST'||req.url!==`/${token}/${frames[index]}`){res.writeHead(404);return res.end()}
const chunks=[];req.on('data',b=>chunks.push(b));req.on('end',()=>{
const image=Buffer.concat(chunks);
if(full)encoder.stdin.write(image);else fs.writeFileSync(`previews/LUMEN_proof_${frames[index]}.png`,image);
index++;res.end('ok');
if(index===frames.length){if(full)encoder.stdin.end();server.close();browser.kill()}
})
});
server.listen(0,'127.0.0.1',()=>{
browser=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless','--no-first-run','--user-data-dir='+profile,`http://127.0.0.1:${server.address().port}/${token}`]);
browser.once('exit',()=>{server.close();if(index!==frames.length)process.exitCode=1;fs.rmSync(profile,{recursive:true,force:true,maxRetries:4})})
})
