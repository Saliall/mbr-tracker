import test from 'node:test';
import assert from 'node:assert/strict';
import {exactHand,toggleCard,validSelection} from '../../src/rangeLabUI.ts';
test('exact personal hand never interprets a class or range as Hero cards',()=>{
 assert.deepEqual(exactHand('AsKh'),['As','Kh']);
 assert.deepEqual(exactHand('KhAs:75'),['Kh','As']);
 for(const text of ['AKo','AsKh,KcQs','AsAs','AsKh:0','AsKh:101','AsKh:invalid'])assert.deepEqual(exactHand(text),[]);
});
test('card picker enforces boundaries and blockers, allows removal',()=>{
 assert.deepEqual(toggleCard(['As','Kh'],'As',[],2),['Kh']);
 assert.deepEqual(toggleCard(['As'],'Kh',['Kh'],2),['As']);
 assert.deepEqual(toggleCard(['As','Kh'],'2c',[],2),['As','Kh']);
 assert.deepEqual(toggleCard(['As'],'2c',[],2),['As','2c']);
 assert.equal(validSelection('board',['As','Kh']),false);
 assert.equal(validSelection('board',['As','Kh','2c']),true);
 assert.equal(validSelection('hero',['As']),false);
 assert.equal(validSelection('hero',[]),true);
 assert.equal(validSelection('dead',['2c','2c']),false);
});

import {historyFor,editRange,stepRange,strokeWeight} from '../../src/rangeLabUI.ts';
test('one undo per stroke, exact notation round trip, new edit drops redo',()=>{
 const h=historyFor('AKs:50,AhKh:0');
 const moved=editRange(editRange(h,'AA'),'AA,KK',true);
 const back=stepRange(moved,false);
 assert.equal(back.text,h.text);
 assert.deepEqual(stepRange(back,true),moved);
 assert.deepEqual(editRange(back,'QQ').future,[]);
 assert.equal(stepRange(h,false),h);
 assert.equal(editRange(h,h.text),h);
});
test('only uniform classes at the brush weight toggle off',()=>{
 const rows=[{cls:'AKs',weight:0.5},{cls:'AKs',weight:0.5},{cls:'AA',weight:0}];
 assert.equal(strokeWeight(rows,'AKs',0.5),0);
 assert.equal(strokeWeight(rows,'AKs',1),1);
 rows[0].weight=0;
 assert.equal(strokeWeight(rows,'AKs',0.5),0.5);
});

import {categoryRank} from '../../src/rangeLabUI.ts';
test('consistent poker order with backdoors and unknown labels last',()=>{
 for(const expected of [['quads','trips','two_pair','pair','high_card'],['set','overpair','top_pair','underpair'],['flush_draw','gutshot','backdoor_flush','other']]){
  assert.deepEqual([...expected].reverse().sort((a,b)=>categoryRank(a)-categoryRank(b)),expected);
 }
});
