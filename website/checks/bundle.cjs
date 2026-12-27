/* Run from the website directory. The portable file must work without network I/O. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const os=require('node:os');
const path=require('node:path');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'feltarc-check-'));
const file=path.join(dir,'Feltarc.html');
try{
  execFileSync('python3',['tools/standalone.py',file]);
  const html=fs.readFileSync(file,'utf8');
  assert(!/<script[^>]+src=|rel="stylesheet"|src="https?:|url\(https?:|assets\//i.test(html));
  assert(html.includes('data:image/webp;base64,'));
  assert(html.includes('data:image/svg+xml;base64,'));
  assert(html.includes('SIL OPEN FONT LICENSE'));
  const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length,6);
  for(const entry of scripts)new Function(entry[1]);
  const original=fs.readFileSync('dist/index.html','utf8');
  assert(original.includes('noindex,nofollow'));
  for(const [,f]of original.matchAll(/(?:src|href)="([^"#]+)"/g))assert(fs.existsSync('dist/'+f),f);
  console.log('Portable HTML and external asset paths OK');
}finally{fs.rmSync(dir,{recursive:true})}
