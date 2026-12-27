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
eval(fs.readFileSync('dist/poker.js','utf8')+`
const s=sample[0],flop=s.board.slice(0,3),weights=newWeights(),d=distribution(s.hero,flop,weights,[]);
const onlyPair={ids:new Set(d.items.filter(c=>c.tags.includes('c1')).map(c=>c.id))};
const a=distribution(s.hero,flop,weights,[onlyPair]);
assert(a.total>0&&a.total<d.total&&a.items.every(c=>c.tags.includes('c1')));
assert.equal(a.cats.fd,undefined); // Qs is blocked, 8s and 5s are on board.
const air={ids:new Set(d.items.filter(c=>c.tags.includes('c0')).map(c=>c.id))};
const sd={ids:new Set(d.items.filter(c=>c.tags.includes('sd')).map(c=>c.id))};
const t=distribution(s.hero,s.board.slice(0,4),weights,[air,sd]);
assert(t.total<a.total&&t.total>0);
const royal=cards('As Ks Qs Js Ts'),hero=cards('3c 3h'),dr=distribution(hero,royal,weights,[]);
assert.equal(equity(hero,royal,dr).pct,50);
assert.equal(equity(hero,royal,dr).tie,100);
assert(Math.abs(equity(s.hero,flop,d).pct-89)<2);
console.log('Filters, ties and weighted equity OK')
`)
const lab=fs.readFileSync('dist/labs.js','utf8');
eval(fs.readFileSync('dist/poker.js','utf8')+lab.slice(lab.indexOf('const libraries='),lab.indexOf('function mixStyle'))+`
for(let b of books)for(let k of matrix)for(let a of [0,1,2])for(let f of [0,17,50,77,100]){
 let v=redistribute(b[k],a,f);assert.equal(v[a],f);assert(v.every(i=>i>=0&&i<=100));assert.equal(v.reduce((a,b)=>a+b),100);
}
assert.deepEqual(books[0].AQs,[65,35,0]);console.log('Mixed frequencies OK')
`)
eval(fs.readFileSync('dist/poker.js','utf8')+`
const ex=sample[0],cases=[3,4,5].map(n=>knownEquity(ex.hero,ex.villain,ex.board.slice(0,n)));
assert.deepEqual(cases.map(o=>[o.win,o.tie,o.loss]),[[912,12,66],[42,0,2],[0,0,1]]);
console.log('Known cards: 990 / 44 / 1 boards OK')
`)
