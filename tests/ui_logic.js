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
// shared lists: the model keeps unused names, renaming reaches helper KPIs too, removing moves the KPIs
eval(read('core').split('\n').filter(l=>/^(const LISTS|function renameItem)/.test(l)).join('\n').replace(/\bM\b/g,'lists')+';Object.assign(globalThis,{listOf,renameItem,sameItem})');
globalThis.lists={groups:['Unused'],units:[],metrics:[{group:'Sales',unit:'USD'},{group:'Sales',unit:'%',hidden:true},{unit:''}]};lists.groups=listOf(lists,'group');lists.units=listOf(lists,'unit');
assert.deepStrictEqual([lists.groups,lists.units],[['Unused','Sales'],['%','USD']]);assert.strictEqual(sameItem('group','sales'),'Sales');
renameItem('group','Sales','Revenue');assert.deepStrictEqual([lists.groups,lists.metrics.map(m=>m.group)],[['Unused','Revenue'],['Revenue','Revenue',undefined]]);
renameItem('group','Revenue','');assert.deepStrictEqual([listOf(lists,'group'),lists.metrics[1].group],[['Unused'],'']);
renameItem('unit','USD','VND');assert.deepStrictEqual([listOf(lists,'unit'),lists.metrics[0].unit],[['%','VND'],'VND']);
// dashboards: older models get the same ids on every load, sizes stay in the grid, ids survive a second pass
eval(read('core').split('\n').filter(l=>/^(const sizeOf|function fitDashboards|  ?const all=|  ?for\(const d of m\.dashboards\))/.test(l)).join('\n')+';Object.assign(globalThis,{fitDashboards,sizeOf,fitSize})');
const boards=m=>{fitDashboards(m);return m.dashboards},older=()=>({dashboard:[{type:'kpi',metric:'a'},{type:'line',metric:'a',by:'m',wide:true},{type:'bar',metric:'a',by:'c'}]});
assert.deepStrictEqual(boards(older()),[{id:'main',label:'Main dashboard',widgets:[{type:'kpi',metric:'a',id:'w1',w:3,h:3},{type:'line',metric:'a',by:'m',id:'w2',w:12,h:6},{type:'bar',metric:'a',by:'c',id:'w3',w:6,h:6}]}]);
assert.deepStrictEqual(boards({}),[{id:'main',label:'Main dashboard',widgets:[]}]);
const twice=boards({dashboards:[{id:'a',label:'A',widgets:[{type:'bar'},{id:'w1',type:'kpi',w:99,h:0.2},{id:'w1',type:'bar',w:'x" onload="',h:7}]},{id:'a',label:'B'}]});
assert.deepStrictEqual(twice.map(d=>d.id),['a','d1']);assert.deepStrictEqual(twice[0].widgets.map(w=>[w.id,w.w,w.h]),[['w2',6,6],['w1',12,2],['w3',6,7]]);assert.deepStrictEqual(boards({dashboards:JSON.parse(JSON.stringify(twice))}),twice);
// another chart type keeps the KPIs and the dimension when they fit, and finds a dimension when they do not
eval(read('screens').split('\n').filter(l=>/^(const splits|function asType| if\(type===?'table'|  ?if\(type!=='kpi'|  ?\[n\.w)/.test(l)).join('\n').replace(/\bM\b/g,'some')+';Object.assign(globalThis,{asType})');
globalThis.some={dimensions:[{name:'center'},{name:'month',time_grain:'month'}]};globalThis.kpi=n=>['a','b'].includes(n)?{name:n}:null;globalThis.E={allowed:m=>m.name==='b'?['center']:['center','month']};
assert.deepStrictEqual(asType({id:'x',type:'columns',metric:'a',metric2:'b',by:'center',w:8,h:5},'table'),{id:'x',type:'table',w:8,h:5,metrics:['a','b'],by:'center'});
assert.deepStrictEqual(asType({id:'x',type:'bar',metric:'a',by:'center',title:'T',w:4,h:5},'line'),{id:'x',type:'line',title:'T',w:4,h:5,metric:'a',by:'month'});
assert.deepStrictEqual(asType({id:'x',type:'bar',metric:'a',by:'center',w:4,h:9},'kpi'),{id:'x',type:'kpi',w:3,h:3,metric:'a'});
assert.strictEqual(asType({id:'x',type:'bar',metric:'b',by:'center',w:4,h:9},'line'),null);assert.strictEqual(asType({id:'x',type:'bar',metric:'gone',by:'center'},'table'),null);
console.log('ok');
