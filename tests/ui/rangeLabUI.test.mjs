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
