/* Run from a checked-out UX candidate after npm ci; invokes actual TS validators.
   This complements, and does not replace, rendered Qt checks. */
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {createRequire}=require('node:module');
const req=createRequire(path.join(process.cwd(),'package.json'));
const es=req('esbuild'),src=path.resolve('src');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'mbr-ux-cross-'));
const cases=[['buyin','.'],['buyin','free'],['buyin','0'],['position','NOSEAT'],['buyin','0.25']];
try{
 const dest=path.join(dir,'probe.cjs');
 es.buildSync({stdin:{contents:fs.readFileSync(path.join(src,'ResearchFilters.tsx'),'utf8')+
  '\nexport {validBasics};',sourcefile:'Probe.tsx',resolveDir:src,loader:'tsx'},
  bundle:true,format:'cjs',platform:'node',outfile:dest,loader:{'.css':'empty'}});
 global.location={hash:''};global.window={};global.localStorage={getItem:()=>null};
 const {validBasics}=require(dest);
 for(const [k,v] of cases){
  const basic={position:'',min_bb:'',max_bb:'',buyin:'',date_from:'',date_to:'',[k]:v};
  const got=validBasics(basic,true),want=k==='buyin'&&v==='0.25';
  console.log(k,v,{got,want});
  if(got!==want)process.exitCode=1;
 }
}finally{fs.rmSync(dir,{recursive:true,force:true})}
