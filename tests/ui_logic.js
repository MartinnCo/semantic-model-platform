// Small checks of page logic that need no browser.  node tests/ui_logic.js
const fs=require('fs'),assert=require('assert'),read=f=>fs.readFileSync(`${__dirname}/../ui/src/${f}.js`,'utf8');
globalThis.document={querySelector:()=>null};
const lines=read('assistant').split('\n').filter(l=>/^(const words|const VI_|function (english|leftover)|const FILLER)/.test(l)).join('\n');
eval([read('engine'),read('data'),lines].join('\n')+';Object.assign(globalThis,{Engine,english,leftover,bo})');
// a field with very many different values can be a dimension without stopping the page
const v=Float64Array.from({length:900},(_,i)=>i),model={datasets:[{name:'t',label:'T',primary_key:['n'],columns:[{name:'n',type:'integer',label:'N'}]}],relationships:[],dimensions:[{name:'n',label:'N',column:'t.n'}],metrics:[]};
assert.ok(!Engine.open(model,()=>({rows:900,cols:{n:{type:'integer',v}}})).dimValues('n'));
const says=(q,e)=>assert.ok(english(bo(q)).includes(` ${e} `),`${q} should mean ${e}, got ${english(bo(q))}`);
says('Tổng quân số','headcount');says('cán bộ nữ theo trung tâm','female headcount');says('cán bộ nữ theo trung tâm','center');says('Tỷ lệ nghỉ việc','turnover rate');
assert.ok(!english(bo('Bao nhiêu nhân viên nghỉ việc?')).includes('headcount'));assert.strictEqual(english(bo('Revenue by region')),' revenue by region ');
const left=(q,...known)=>leftover(bo(q),known).join(' ');
assert.strictEqual(left('Cost of sales','revenue','sales'),'cost');assert.strictEqual(left('Tổng quân số năm 2026?','headcount'),'');assert.strictEqual(left('What was revenue by region in March 2025?','revenue','region'),'');
assert.strictEqual(left('New hires in the Marketing Center','new hires'),'marketing center');
console.log('ok');
