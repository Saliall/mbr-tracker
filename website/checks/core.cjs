const fs=require('node:fs'),assert=require('node:assert/strict');
eval(fs.readFileSync('dist/poker.js','utf8')+`
assert.equal(Object.values(combos).flat().length,1326);
for(let s of [...sample,...matrix.map(spotFor)]){
 assert.equal(new Set([...s.hero,...s.villain,...s.board]).size,9);
 for(let t of timeline(s))assert(Math.abs(t.pot+t.stacks.reduce((a,b)=>a+b)-125)<1e-8);
}
for(let n of [7,30,90]){
 const d=stats(n);
 assert.equal(Object.values(d.keys).reduce((a,b)=>a+b),d.n);
 assert.equal(d.line.at(-1),d.profit)
}
assert.equal(score(cards('As 2h 3d 4s 5c Qs Ks')),4*BASE+5);
assert(score(cards('Ah Ad Ac 3h 3d 3c 2h'))>score(cards('Kh Kd Kc As Ah 7s 8s')));
assert(score(cards('As Ks Qs Js Ts 2h 4h'))>score(cards('Ah Ac As Ad 9d Ts Kc')));
console.log('Cards, ledger, chip conservation and hand ranks OK')
`)
