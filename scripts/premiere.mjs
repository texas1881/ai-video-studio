import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { join, delimiter } from 'node:path';
import { existsSync } from 'node:fs';

const root = fileURLToPath(new URL('../', import.meta.url));
const bin = join(root, 'tools', 'ffmpeg', 'ffmpeg-9.1-essentials_build', 'bin');
const powershell = join(process.env.SystemRoot, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe');
const copy = process.argv.length === 3 && process.argv[2] === '--copy-token';
if (!copy && process.argv.length !== 2) throw Error('Unexpected arguments');
const decrypt = `
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Security
$data=[IO.File]::ReadAllBytes((Join-Path $PWD 'config\\premiere-uxp.dpapi'))
$bytes=[Security.Cryptography.ProtectedData]::Unprotect($data,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser)
if($bytes.Length -ne 32){throw 'Invalid key'}
$key=[BitConverter]::ToString($bytes).Replace('-','')
${copy ? 'Set-Clipboard -Value $key' : '[Console]::Write($key)'}`;
const key = execFileSync(powershell, ['-NoProfile', '-NonInteractive', '-Command', decrypt],
  { cwd:root, windowsHide:true, encoding:'utf8' });
if (copy) {
  console.log('UXP anahtarı panoya kopyalandı. Panele yapıştırdıktan sonra panoyu temizleyin.');
} else {
  if (!/^[A-F0-9]{64}$/.test(key)) throw Error('UXP token unavailable');
  if (process.env.PREMIERE_MCP_CAPABILITIES !== 'inspect,edit,export,filesystem') throw Error('Unexpected authority profile');
  for (const exe of ['ffmpeg','ffprobe']) {
    const file = join(bin, exe+'.exe');
    if (!existsSync(file)) throw Error('Missing '+exe);
    process.env[exe.toUpperCase()+'_PATH'] = file;
  }
  process.env.PATH = bin + delimiter + process.env.PATH;
  process.env.PREMIERE_UXP_TOKEN = key;
  await import('../mcp/premiere-pro/dist/index.js');
}
