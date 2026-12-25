/* ---------- helpers ---------- */
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],clone=x=>JSON.parse(JSON.stringify(x));
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>`&#${c.charCodeAt()};`),many=(n,t,all)=>`${num(n)} ${n===1?t:all||t+'s'}`;
const num=(v,d=0)=>v.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d}),newId=p=>`${p}${Date.now().toString(36)}${Math.random().toString(36).slice(2,6)}`;
const today=()=>new Date().toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
const EMBED=JSON.parse($('#data').textContent),SAMPLES=EMBED.samples;

/* ---------- state ----------
   DOCS: every model in this browser. D: the open one. M: its specification. E: the engine for M. DATA: table contents by data id. */
let DOCS=[],D=null,M=null,E=null;const DATA=new Map;
const S={screen:'overview',period:'',pick:{},kpi:'',table:'',field:'',by:'',trace:'',sim:null,edit:false,dash:'',slices:{},open:{},side:'table',tab:'fields',kpiTab:'result',zoom:.8,x:0,y:0};
const ROLE={fact:'Fact',dimension:'Dimension',history:'History'},ROLE_ICON={fact:'cube',dimension:'table',history:'clock'},KIND={event:'Events: each row happened once',periodic:'Totals per period',snapshot:'Snapshot: the same things counted again each time'},TYPE={string:'Text',integer:'Whole number',decimal:'Decimal number',date:'Date'};
const GRAIN={year:'Year',quarter:'Quarter',month:'Month'},UI_KEY='semantic-studio-ui';

const setOf=n=>M.datasets.find(d=>d.name===n),fieldOf=(t,c)=>setOf(t)?.columns.find(x=>x.name===c),kpi=n=>M.metrics.find(m=>m.name===n),dimOf=n=>M.dimensions.find(d=>d.name===n),shown=()=>M.metrics.filter(m=>!m.hidden);
const tableLabel=n=>setOf(n)?.label||n,rowsOf=n=>DATA.get(setOf(n)?.data)?.rows??0,dataOf=n=>DATA.get(setOf(n)?.data);
const fieldLabel=k=>{const [t,c]=k.split('.');return fieldOf(t,c)?.label||c};
const engine=()=>{const by=new Map(M.datasets.map(d=>[d.name,DATA.get(d.data)]));E=viewing()?remote(M,D.id,VIEW):Engine.open(M,n=>by.get(n),new Set(S.sim?[S.sim]:[]),new Set(M.datasets.flatMap(d=>closedIn(d,'*')?[d.name,...d.columns.map(c=>`${d.name}.${c.name}`)]:(by.get(d.name)?.closed||[]).map(c=>`${d.name}.${c}`))));CHECKS=null};
// The server leaves out tables and fields this person has no access to, and says which
const closedIn=(d,c)=>!!DATA.get(d.data)?.closed?.some(x=>x===c||x==='*');
/* For people who only view: numbers and values come from the server, a moment later. The first ask() for a number says "pending", and the page is drawn again when it is there */
const PENDING='Loading…';let VIEW=null;
function remote(model,id,view){const local=Engine.open(model,()=>null),got=new Map;let queue=[];
 const send=async()=>{const now=queue.splice(0,200);let l;try{l=await call(`models/${id}/query`,{queries:now.map(x=>x[1])})}catch(e){l=now.map(()=>({error:e.message}))}now.forEach(([k],i)=>got.set(k,l[i].error?l[i]:{rows:new Map(l[i].rows.map(([k,v])=>[k,v==='hidden'?NaN:v])),sql:l[i].sql}));if(queue.length)send();if(E===me)draw(true)};
 const look=(m,q={})=>{const x={metric:typeof m==='string'?m:m.name,by:q.by||null,filters:q.filters||[],period:q.period},k=JSON.stringify(x);if(!got.has(k)){got.set(k,{error:PENDING});if(queue.push([k,x])===1)setTimeout(send)}const r=got.get(k);if(r.error)throw new Engine.QueryError(r.error===PENDING?'pending':'server',r.error);return r};
 const reach=(m,d)=>{const t=view.reach[m.name]?.[d];return t?new Engine.QueryError('closed',t):null};
 const me={...local,query:(m,q)=>look(m,q).rows,sql:(m,q)=>look(m,q).sql,reach,allowed:m=>model.dimensions.filter(d=>(!m.dimensions||m.dimensions.includes(d.name))&&!reach(m,d.name)).map(d=>d.name),extent:()=>view.extent,dimValues:n=>view.values[n]??null};return me}
// What part of the data the numbers on screen stand for, when that is not all of it
const scopeNote=()=>{const v=viewing()&&VIEW,l=[...(v?.scope||[]).map(s=>s.values.length?`You see ${s.label}: ${s.values.join(', ')}`:`You see no rows by ${s.label}`),...(v?.few?[`Figures about fewer than ${v.few} people are hidden`]:[])];return l.length?`<p class="phu hang" style="flex-wrap:nowrap">${I('lock',14)}<span>${esc(l.join('. '))}.</span></p>`:''};
const sqlOf=(m,q)=>{let s;return E.attempt(()=>{s=E.sql(m,q)})?.message??s};
const blankModel=(label,description='')=>({spec_version:'0.2',name:snake(label)||'model',label,version:'0.1.0',description,datasets:[],relationships:[],dimensions:[],metrics:[],dashboards:[],questions:[],connections:[],units:['%','USD','VND','people','hours']});
// Groups and units: names shared by KPIs, kept in the model so that an unused one stays. % is built in, because it changes how numbers are shown
const LISTS={group:['groups','group'],unit:['units','unit']},listOf=(m,k)=>[...new Set([...(k==='unit'?['%']:[]),...(m[LISTS[k][0]]||[]),...m.metrics.map(x=>x[k])])].filter(Boolean),keepLists=m=>{for(const k in LISTS)m[LISTS[k][0]]=listOf(m,k)},sameItem=(k,v)=>listOf(M,k).find(x=>x.toLowerCase()===v.toLowerCase());
function renameItem(k,from,to){const l=LISTS[k][0];M[l]=to?M[l].map(x=>x===from?to:x):M[l].filter(x=>x!==from);for(const m of M.metrics)if(m[k]===from)m[k]=to}
const fit=m=>{for(const k of ['datasets','relationships','dimensions','metrics','questions','connections'])m[k]??=[];for(const m1 of m.metrics)m1.status??='draft';keepLists(m);fitDashboards(m);return m};
/* Dashboards: [{id, label, widgets: [{id, type, ..., w, h}]}]. Access rules on the server point to these ids: never change one.
   w is columns out of 12, h is rows. Ids made here for older models must come out the same on every load, because a viewer cannot save them. */
const sizeOf=type=>type==='kpi'?[3,3]:['line','columns'].includes(type)?[12,6]:[6,6],clamp=(v,lo,hi)=>Math.min(hi,Math.max(lo,Math.round(v))),fitSize=(type,w,h)=>[clamp(w,type==='kpi'?2:3,12),clamp(h,type==='kpi'?2:4,20)];
function fitDashboards(m){if(!m.dashboards?.length)m.dashboards=[{id:'main',label:'Main dashboard',widgets:m.dashboard||[]}];delete m.dashboard;
 const all=m.dashboards.flatMap(d=>[d,...(d.widgets??=[])]),taken=new Set(all.map(x=>x.id)),seen=new Set,name=(x,p)=>{if(!x.id||seen.has(x.id)){let n=1;while(taken.has(p+n))n++;x.id=p+n;taken.add(x.id)}seen.add(x.id)};
 for(const d of m.dashboards){name(d,'d');for(const w of d.widgets){name(w,'w');const [a,b]=sizeOf(w.type);[w.w,w.h]=fitSize(w.type,+w.w||(w.wide?12:w.type==='kpi'?a:6),+w.h||b);delete w.wide}}}
const charts=()=>M.dashboards.flatMap(d=>d.widgets),chartOf=id=>charts().find(w=>w.id===id),homeOf=id=>M.dashboards.find(d=>d.widgets.some(w=>w.id===id)),dash=()=>M.dashboards.find(d=>d.id===S.dash)||M.dashboards[0];

/* ---------- history and saving ---------- */
let before='',undoList=[],redoList=[],saveTimer;
const save=()=>{clearTimeout(saveTimer);saveTimer=setTimeout(()=>{if(!D||!can('edit'))return;D.model=M;Store.put('models',D.id,clone(D))},150);saveUi()};
const saveUi=()=>{try{localStorage[UI_KEY]=JSON.stringify({doc:D?.id,screen:S.screen,period:S.period,dash:S.dash})}catch{}};
// Every change goes through here: one step to undo, a fresh engine, a save
function change(message,edit){if(!can('edit')){draw(true);toast('Your role can view this model, not change it');return false}const r=edit();if(r===false)return false;keepLists(M);undoList.push(before);if(undoList.length>60)undoList.shift();redoList=[];before=JSON.stringify(M);D.dirty=true;D.updated=Date.now();engine();save();draw(true);if(message)toast(message,true);return true}
const step=(a,b)=>{if(!a.length)return false;b.push(before);before=a.pop();M=D.model=JSON.parse(before);D.dirty=true;S.pick={};engine();save();draw(true);return true};
const undo=()=>step(undoList,redoList)&&toast('Undone'),redo=()=>step(redoList,undoList)&&toast('Redone');
// The server sends KPIs back to draft when their definition was never confirmed by an approver
function backToDraft(id,names){const doc=DOCS.find(d=>d.id===id);if(!doc)return;for(const m of doc.model.metrics)if(names.includes(m.name))m.status='draft';if(doc===D){before=JSON.stringify(M);engine();draw(true)}toast(`${many(names.length,'KPI')} went back to draft. An approver can review ${names.length===1?'it':'them'}`)}
let toastTimer;const toast=(t,canUndo)=>{const x=$('#toast');x.textContent=t;if(canUndo){const b=document.createElement('button');b.className='lk';b.textContent='Undo';b.onclick=undo;x.append(b)}clearTimeout(toastTimer);toastTimer=setTimeout(()=>x.textContent='',canUndo?6000:3800)};

/* ---------- models ---------- */
async function addSample(key){const doc={id:newId('m'),sample:key,model:sampleBase(key),versions:[],updated:Date.now()};DOCS.push(doc);await Store.put('models',doc.id,clone(doc));return doc}
const sampleReady={};
async function loadData(models){const need=new Set(models.flatMap(m=>m.datasets.map(d=>d.data)).filter(x=>x&&!DATA.has(x)));
 if(!API)for(const k of new Set([...need].filter(x=>x.startsWith('sample:')).map(x=>x.split(':')[1]))){const t=await (sampleReady[k]??=unpack(SAMPLES[k].data));for(const n in t)DATA.set(`sample:${k}:${n}`,t[n])}
 for(const x of need)if(API||!x.startsWith('sample:')){const t=await Store.get('tables',x).catch(()=>null);if(t)DATA.set(x,t)}}
async function openDoc(doc,screen){if(viewing())VIEW=await call(`models/${doc.id}/view`).catch(e=>{toast(e.message);return {extent:null,values:{},reach:{}}});else await loadData([doc.model]);D=doc;M=fit(doc.model);before=JSON.stringify(M);undoList=[];redoList=[];Object.assign(S,{pick:{},kpi:'',table:'',field:'',by:'',trace:'',sim:null,edit:false,dash:'',slices:{},open:{},period:''});engine();saveUi();go(screen||(M.datasets.length?'overview':'sources'))}
async function newDoc(label,description){const doc={id:newId('m'),model:blankModel(label,description),versions:[],updated:Date.now()};DOCS.push(doc);await Store.put('models',doc.id,clone(doc));await openDoc(doc,'sources');toast(`Created ${label}`)}
async function copyDoc(doc){const c=clone(doc);c.id=newId('m');c.model.label=`${doc.model.label} copy`;c.model.name=snake(c.model.label);c.versions=[];c.copyOf=doc.id;delete c.sample;c.updated=Date.now();DOCS.push(c);await Store.put('models',c.id,clone(c));draw(true);toast(`Copied to ${c.model.label}`)}
async function dropDoc(doc){if(!await Store.drop('models',doc.id))return;DOCS=DOCS.filter(d=>d!==doc);if(D===doc){D=null;if(DOCS.length)await openDoc(DOCS[0],'models');else{M=null;E=null;saveUi();go('models')}}else draw(true);sweep();toast(`Deleted ${doc.model.label}`)}
// Remove stored tables that no model or published version uses any more
async function sweep(){if(!can('edit'))return;const used=new Set(DOCS.flatMap(d=>[d.model,...d.versions.map(v=>v.model)]).flatMap(m=>m.datasets.map(x=>x.data))),keys=await Store.keys('tables').catch(()=>null);for(const k of keys||[])if(!used.has(k)&&!undoList.some(u=>u.includes(k)))Store.drop('tables',k)}
const keepTable=async data=>{const k=newId('t');DATA.set(k,data);if(!await Store.put('tables',k,data))toast('The data could not be saved. Export the model before you close the page.');return k};

/* ---------- periods and numbers ---------- */
const years=()=>{const x=E.extent();if(!x)return [];const a=+Engine.fromDay(x[0]).slice(0,4),b=+Engine.fromDay(x[1]).slice(0,4);return Array.from({length:Math.min(b-a+1,30)},(_,i)=>String(b-i)).reverse()};
const period=()=>{const y=years();if(S.period!=='all'&&!y.includes(S.period))S.period=y.at(-1)||'all';return S.period};
const periodName=p=>p==='all'||!p?'all dates':/^\d{4}-\d\d$/.test(p)?monthName(p):p.replace(/(\d{4})-(Q\d)/,'$2 $1'),MONTHS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],monthName=k=>`${MONTHS[k.slice(5)-1]} ${k.slice(0,4)}`;
const short=v=>{const a=Math.abs(v);return a>=1e9?num(v/1e9,1)+'B':a>=1e6?num(v/1e6,1)+'M':a>=1e5?num(v/1e3,0)+'K':num(v,a<100&&!Number.isInteger(v)?1:0)};
// NaN: the server hides this figure, because it is about too few people
const known=v=>v!=null&&v===v,show=(m,v)=>v==null?'–':v!==v?'Hidden':m.unit==='%'?num(v*100,1)+'%':num(v,Math.abs(v)<10&&!Number.isInteger(+v.toFixed(6))?2:Math.abs(v)<1000&&!Number.isInteger(+v.toFixed(6))?1:0),unit=m=>m.unit&&m.unit!=='%'?' '+m.unit:'';
// Ask the engine; a problem becomes text instead of an exception
const ask=(m,q)=>{try{return {rows:E.query(m,q),value:q.by?null:E.query(m,q).get('')??null}}catch(e){if(!(e instanceof Engine.QueryError))throw e;return {error:e.message,code:e.code,at:e.at,pending:e.code==='pending'}}};
const keyName=(dim,k)=>{const d=dimOf(dim);if(d?.time_grain==='month')return monthName(k);if(d?.time_grain==='quarter')return k.replace(/(\d{4})-(Q\d)/,'$2 $1');if(k===Engine.BLANK)return 'Empty';const [t,c]=(d?.column||'.').split('.');return fieldOf(t,c)?.values?.[k]||k};
const against=(m,q)=>{const p=q.period,prev=/^\d{4}$/.test(p)&&String(p-1);if(!prev||!years().includes(prev))return '';const a=ask(m,q).value,b=ask(m,{...q,period:prev}).value;if(!known(a)||!known(b))return '';const d=a-b;return Math.abs(d)<1e-9?`Unchanged from ${prev}`:`${d>0?'Up':'Down'} ${m.unit==='%'?num(Math.abs(d)*100,1)+' pts':show(m,Math.abs(d))} from ${prev}`};
const slicesFor=m=>{const all=Object.entries(S.slices).filter(([,v])=>v),ok=all.filter(([d])=>dimOf(d)&&!E.reach(m,d));return {filters:ok.map(([dim,v])=>({dim,values:[v]})),skipped:all.filter(x=>!ok.includes(x)).map(([d])=>dimOf(d)?.label||d)}};

/* ---------- checks ---------- */
const RULES=[['fanout','Double counting in joins','The key on the target table must be unique'],['paths','Ambiguous or missing paths','Every KPI reaches each dimension it allows by one path'],['fields','Fields exist in the source','Everything the model uses is still in the data'],['sums','Right aggregation','Never add up rates, ages or snapshots over time'],['types','Data types and formulas','Sums use numbers, and every formula can be read'],['match','Keys find their match','Rows without a match end up under Empty'],['keys','Keys and grain','Each table says what one row is, and its key is unique'],['tests','Verification questions','Saved questions still return the expected result'],['status','KPI review','Someone has reviewed every definition']];
const RULE_OF={fanout:'fanout',ambiguous:'paths',nopath:'paths',missing:'fields',type:'types',syntax:'types',cycle:'types',notime:'types'};
let CHECKS=null;
function checks(){if(CHECKS)return CHECKS;if(viewing())return CHECKS=[];let closed=0;const out=[],add=(level,rule,title,text,to,fix)=>{if(text.includes(Engine.CLOSED))closed++;else out.push({level,rule,title,text,to,fix})}; // what is closed to this person is not a fault of the model
 for(const r of M.relationships){const name=`${tableLabel(r.from)} to ${tableLabel(r.to)}`,e=E.attempt(()=>{if(E.unique(r.to,r.to_columns)){const o=E.orphans(r);if(o.missing)add('warn','match','Some keys find no match',`${name}: ${many(o.missing,'row')} of ${num(o.rows)} have a ${fieldLabel(`${r.from}.${r.from_columns[0]}`).toLowerCase()} that is not in ${tableLabel(r.to)}.`,{rel:r.name});return}const f=E.fanout(r);
   add('err','fanout','This join counts rows more than once',`${name}: ${fieldLabel(`${r.to}.${r.to_columns[0]}`).toLowerCase()} has repeated values in ${tableLabel(r.to)}. ${f.date?`On ${niceDate(f.date)}, `:''}${num(f.rows)} rows become ${num(f.after)}. KPIs refuse to use this join.${setOf(r.to).scd?' This table keeps several versions of each item, so join on the version key.':''}`,{rel:r.name},'rel')});
  if(e)add('err',RULE_OF[e.code]||'fields','A join uses a field that is gone',e.message+'.',{rel:r.name},'rel')}
 const pair={};for(const r of M.relationships)if(r.default!==false)(pair[`${r.from}>${r.to}`]??=[]).push(r);
 for(const l of Object.values(pair))if(l.length>1)add('err','paths','More than one default path',`${tableLabel(l[0].from)} has ${l.length} default joins to ${tableLabel(l[0].to)}: ${l.map(r=>fieldLabel(`${r.from}.${r.from_columns[0]}`)).join(', ')}. Keep one as the default.`,{rel:l.at(-1).name});
 for(const d of M.datasets){if(!dataOf(d.name)){add('err','fields','Table has no data',`The contents of ${d.label} are missing here. Import the file again.`,{table:d.name});continue}
  if(!d.grain?.trim())add('warn','keys','Table does not say what one row is',`Describe one row of ${d.label}, so nobody counts the wrong thing.`,{table:d.name});
  if(d.primary_key?.length)E.attempt(()=>{if(!E.unique(d.name,d.primary_key))add('err','keys','The key has repeated values',`${d.primary_key.map(k=>fieldLabel(`${d.name}.${k}`)).join(' + ')} should identify one row of ${d.label}, but some values repeat.`,{table:d.name})});
  for(const c of d.columns)if(c.expression){const e=E.check(c.expression,d.name);if(e)add('err',RULE_OF[e.code]||'types','A calculated field does not work',`${c.label} in ${d.label}: ${e.message}.`,{table:d.name})}}
 for(const d of M.dimensions)if(!d.time_grain){const e=E.attempt(()=>{E.dimValues(d.name);const [t,c]=d.column.split('.');E.evalField(t,c)});if(e)add('err',RULE_OF[e.code]||'fields','A dimension does not work',`${d.label}: ${e.message}.`,{table:d.column.split('.')[0]})}
 for(const m of M.metrics){const e=E.problem(m);if(e){add('err',RULE_OF[e.code]||'types','A KPI cannot be computed',`${m.label}: ${e.message}.`,{kpi:m.name});continue}
  if(m.type==='simple'){const c=fieldOf(m.dataset,m.column),t=setOf(m.dataset);if(m.agg==='sum'&&c?.additive===false)add('err','sums','This measure cannot be summed',`${m.label} adds up ${c.label}, which is marked as not additive.`,{kpi:m.name});
   if(t.fact_type==='snapshot'&&m.time_behavior!=='end_of_period'&&t.time_column&&!['min','max'].includes(m.agg))add('err','sums','Snapshots added up over time',`${t.label} counts the same things again each time. ${m.label} must use the last date of the period.`,{kpi:m.name})}
  for(const n of m.dimensions||[]){const e=dimOf(n)?E.reach(m,n):{code:'missing',message:`Dimension ${n} was removed`};if(e)add('err',RULE_OF[e.code]||'paths','A KPI lost a dimension',`${m.label} by ${dimOf(n)?.label||n}: ${e.message}.`,{kpi:m.name})}}
 const bad=questionResults().filter(q=>q.state==='err').length;if(bad)add('warn','tests',`${many(bad,'question')} returned an unexpected result`,'Compare the results, then fix the model or update the expected value.',{screen:'verification'});
 const draft=shown().filter(m=>m.status==='draft');if(draft.length)add('warn','status',`${many(draft.length,'KPI')} still in draft`,`Questions only use reviewed or certified KPIs. Start with ${draft[0].label}.`,{kpi:draft[0].name});
 if(closed)add('warn','fields','Part of this model is not checked',`${many(closed,'part')} could not be checked, because you have no access to a table or field. An admin can check the whole model.`,{screen:'checks'});
 const rank={err:0,warn:1};return CHECKS=out.sort((a,b)=>rank[a.level]-rank[b.level])}
const errors=()=>M?checks().filter(x=>x.level==='err'):[];
const niceDate=s=>{const [y,m,d]=s.split('-');return `${+d} ${MONTHS[m-1]} ${y}`};
const questionResults=()=>M.questions.map(q=>{const m=kpi(q.metric);if(!m)return {q,state:'err',error:'The KPI was removed'};const r=ask(m,{period:q.period,filters:q.filters});if(r.error)return {q,m,state:r.code==='closed'?'none':'err',error:r.error};if(q.expected==null)return {q,m,value:r.value,state:'none'};return {q,m,value:r.value,state:r.value!=null&&Math.abs(r.value-q.expected)<=Math.max(1e-3,Math.abs(q.expected)*1e-5)?'ok':'err'}});

/* ---------- dependents: what else goes when something is removed ---------- */
function dependents({tables=[],metrics=[],dims=[]}){const T=new Set(tables),K=new Set(metrics),X=new Set([...dims,...M.dimensions.filter(d=>d.column&&T.has(d.column.split('.')[0])).map(d=>d.name)]);
 for(const m of M.metrics)if(m.type==='simple'&&T.has(m.dataset))K.add(m.name);
 for(let n=-1;n!==K.size;){n=K.size;for(const m of M.metrics)if(m.type!=='simple'&&E.attempt(()=>{if(E.parts(m).some(p=>K.has(p)))K.add(m.name)}))K.add(m.name)}
 return {tables:[...T],rels:M.relationships.filter(r=>T.has(r.from)||T.has(r.to)).map(r=>r.name),dims:[...X],metrics:[...K],widgets:charts().filter(w=>K.has(w.metric)||K.has(w.metric2)||(w.metrics||[]).some(n=>K.has(n))||X.has(w.by)),questions:M.questions.filter(q=>K.has(q.metric)||(q.filters||[]).some(f=>X.has(f.dim)))}}
function remove(x){for(const n of x.dims){const at=M.dimensions.findIndex(d=>d.name===n),d=M.dimensions[at];if(d?.column)(D.gone??={})[d.column]={d:clone(d),at,kpis:M.metrics.filter(m=>m.dimensions?.includes(n)).map(m=>m.name),tiles:M.dashboards.flatMap(d=>d.widgets.map((w,i)=>[d.id,i,w])).filter(([,,w])=>w.by===n),questions:M.questions.map((q,i)=>[i,q]).filter(([,q])=>(q.filters||[]).some(f=>f.dim===n))}}
 M.datasets=M.datasets.filter(d=>!x.tables.includes(d.name));M.relationships=M.relationships.filter(r=>!x.rels.includes(r.name));M.dimensions=M.dimensions.filter(d=>!x.dims.includes(d.name));M.metrics=M.metrics.filter(m=>!x.metrics.includes(m.name));for(const d of M.dashboards)d.widgets=d.widgets.filter(w=>!x.widgets.includes(w));M.questions=M.questions.filter(q=>!x.questions.includes(q));
 for(const m of M.metrics){if(m.dimensions)m.dimensions=m.dimensions.filter(d=>!x.dims.includes(d));if(m.use_relationships)m.use_relationships=m.use_relationships.filter(r=>!x.rels.includes(r))}}
// Editing a definition sends it, and every KPI built on it, back to draft
function toDraft(name){const seen=new Set([name]);for(let n=0;n!==seen.size;){n=seen.size;for(const m of M.metrics)if(m.type!=='simple')E.attempt(()=>{if(E.parts(m).some(p=>seen.has(p)))seen.add(m.name)})}for(const n of seen){const m=kpi(n);if(m)m.status='draft'}}
const usage=name=>({kpis:M.metrics.filter(m=>m.type!=='simple'&&!E.attempt(()=>E.parts(m))&&E.parts(m).includes(name)),widgets:charts().filter(w=>[w.metric,w.metric2,...(w.metrics||[])].includes(name)),questions:M.questions.filter(q=>q.metric===name)});

/* ---------- impact of a field ---------- */
function impact(key){const rels=M.relationships.filter(r=>r.from_columns.some(c=>`${r.from}.${c}`===key)||r.to_columns.some(c=>`${r.to}.${c}`===key)),broken=[],lost=[];
 for(const m of shown()){if(E.uses(m).fields.has(key))broken.push(m);else{const ds=E.allowed(m).filter(d=>E.uses(m,[d]).fields.has(key));if(ds.length)lost.push({m,dims:ds})}}
 const hit=(n,by)=>broken.some(m=>m.name===n)||by&&lost.some(l=>l.m.name===n&&l.dims.includes(by));return {rels,broken,lost,widgets:charts().filter(w=>[w.metric,w.metric2,...(w.metrics||[])].some(n=>n&&hit(n,w.by))),questions:M.questions.filter(q=>hit(q.metric)||(q.filters||[]).some(f=>hit(q.metric,f.dim)))}}

/* ---------- suggestions: rules, not AI ---------- */
const single=s=>s.replace(/ies$/,'y').replace(/(ss|us)$/,'$1').replace(/([^su])s$/,'$1');
function suggestJoins(only){const out=[],P={};const prof=(t,c)=>P[`${t}.${c}`]??=profile(dataOf(t).cols[c],dataOf(t).rows);
 const tables=M.datasets.filter(d=>dataOf(d.name)),cols=d=>d.columns.filter(c=>!c.expression&&c.type!=='decimal'&&dataOf(d.name).cols[c.name]);
 for(const b of tables)for(const bc of cols(b)){const p=prof(b.name,bc.name);if(!p.unique||p.distinct<2)continue;
  for(const a of tables){if(a===b||only&&!only.has(a.name)&&!only.has(b.name))continue;for(const ac of cols(a)){if(ac.type!==bc.type)continue;const core=single(b.name.replace(/^(dim|fact|tbl)_/,'')),same=ac.name===bc.name&&!['name','id','description','note','notes','status'].includes(ac.name)||ac.name===`${core}_${bc.name}`||['id','code','key'].includes(bc.name)&&ac.name.startsWith(core);
    if(bc.type==='date'&&!(b.columns.some(c=>/year/.test(c.name))&&ac.name===a.time_column||same&&b.role==='dimension'))continue;if(bc.type!=='date'&&!same)continue;
    if(M.relationships.some(r=>r.from===a.name&&r.to===b.name&&r.from_columns[0]===ac.name||r.from===b.name&&r.to===a.name&&r.from_columns[0]===bc.name&&r.to_columns[0]===ac.name)||out.some(o=>o.from===b.name&&o.to===a.name&&o.from_columns[0]===bc.name))continue;
    const A=dataOf(a.name).cols[ac.name],B=dataOf(b.name).cols[bc.name],set=new Set(B.dict||B.v),vals=A.dict||[...new Set(A.v)].filter(x=>x===x);if(!vals.length)continue;const share=vals.filter(x=>set.has(x)).length/vals.length;if(share<.5)continue;
    out.push({from:a.name,from_columns:[ac.name],to:b.name,to_columns:[bc.name],share,one:prof(a.name,ac.name).unique})}}}
 return out.sort((x,y)=>y.share-x.share)}
const addJoin=j=>{const other=M.relationships.some(r=>r.from===j.from&&r.to===j.to&&r.default!==false);M.relationships.push({name:unique(`${j.from}_${j.from_columns[0]}_${j.to}`,new Set(M.relationships.map(r=>r.name))),from:j.from,from_columns:j.from_columns,to:j.to,to_columns:j.to_columns,cardinality:j.many?'many_to_many':j.one?'one_to_one':'many_to_one',default:!other});return M.relationships.at(-1).name};
const NOT_ADDITIVE=/(rate|ratio|price|age|score|percent|pct|level|grade|year|month|quarter|number|rank|index|temperature|latitude|longitude|discount|unit_cost)(_|$)/,KEYISH=/(^|_)(id|sk|key|code|no|number)$/;
function addDimension(t,c){const f=fieldOf(t,c),used=new Set(M.dimensions.map(d=>d.name)),label=M.dimensions.some(d=>bo(d.label)===bo(f.label))?`${setOf(t).label} ${f.label.toLowerCase()}`:f.label;M.dimensions.push({name:unique(snake(label)||'dimension',used),label,column:`${t}.${c}`})}
// Turn a field into a dimension and offer it to the KPIs that can reach it. A dimension removed before comes back as it was
function offerDimension(t,c){const old=D.gone?.[`${t}.${c}`];if(old&&!dimOf(old.d.name)){M.dimensions.splice(old.at,0,clone(old.d));for(const m of M.metrics)if(m.dimensions&&old.kpis.includes(m.name)&&!m.dimensions.includes(old.d.name))m.dimensions.push(old.d.name);const known=x=>[x.metric,x.metric2,...(x.metrics||[])].every(k=>!k||kpi(k));for(const [id,i,w] of old.tiles||[])if(known(w)&&!chartOf(w.id))(M.dashboards.find(d=>d.id===id)||M.dashboards[0]).widgets.splice(i,0,w);for(const [i,q] of old.questions)if(known(q)&&q.filters.every(f=>dimOf(f.dim)))M.questions.splice(i,0,q);return}
 addDimension(t,c);const n=M.dimensions.at(-1).name;engine();for(const m of M.metrics)if(m.dimensions&&!E.reach(m,n)&&!E.leaves(m).some(x=>new RegExp(`\\b${c}\\b`).test(x.filter||'')))m.dimensions.push(n)} // a KPI for women only is not split by gender
function timeDimensions(){if(!M.datasets.some(d=>d.time_column))return;for(const g in GRAIN)if(!M.dimensions.some(d=>d.time_grain===g))M.dimensions.push({name:unique(g,new Set(M.dimensions.map(d=>d.name))),label:GRAIN[g],time_grain:g})}
function suggestDimensions(names){for(const t of names){const d=setOf(t),n=rowsOf(t);for(const c of d.columns)if(c.type==='string'&&!c.expression&&!M.dimensions.some(x=>x.column===`${t}.${c.name}`)&&!KEYISH.test(c.name)&&c.sensitivity!=='personal'){const p=profile(dataOf(t).cols[c.name],n);if(p.distinct>1&&p.distinct<=(d.role==='fact'?30:300)&&(p.distinct<n||d.role!=='fact'))addDimension(t,c.name)}}timeDimensions()}
function suggestKpis(){const out=[],has=(t,a,c)=>M.metrics.some(m=>m.dataset===t&&m.agg===a&&(m.column||'')===(c||''));
 for(const d of M.datasets.filter(d=>d.role==='fact')){const b={type:'simple',dataset:d.name,group:d.label,time_behavior:d.fact_type==='snapshot'?'end_of_period':'within_period'};if(!has(d.name,'count'))out.push({...b,label:`Number of ${d.label.toLowerCase()}`,agg:'count',unit:'rows',description:`Rows in ${d.label}.`});
  for(const c of d.columns){if(['integer','decimal'].includes(c.type)&&!KEYISH.test(c.name)){const agg=c.additive===false?'avg':'sum';if(!has(d.name,agg,c.name))out.push({...b,label:`${agg==='avg'?'Average':'Total'} ${c.label.toLowerCase()}`,agg,column:c.name,unit:'',description:`${agg==='avg'?'Average':'Sum'} of ${c.label} in ${d.label}.`})}else if(KEYISH.test(c.name)&&!c.expression&&dataOf(d.name)?.cols[c.name]){const p=profile(dataOf(d.name).cols[c.name],rowsOf(d.name));if(!p.unique&&p.distinct>20&&!has(d.name,'count_distinct',c.name))out.push({...b,label:`Distinct ${c.label.replace(/ (id|key|code)$/i,'').toLowerCase()} count`,agg:'count_distinct',column:c.name,unit:'',description:`Different ${c.label} values in ${d.label}.`})}}}
 return out}
const addMetric=m=>{const used=new Set(M.metrics.map(x=>x.name));let n=snake(m.label)||'kpi';if(/^(and|or|not|in|is|null|between|date|interval|months?|years?|days?)$/.test(n))n+='_kpi';M.metrics.push({name:unique(n,used),status:'draft',...m});return M.metrics.at(-1).name};

/* ---------- YAML and project files ---------- */
const yamlValue=v=>v==null?'null':typeof v!=='string'?String(v):/^[A-Za-z_][\w .()/-]*$/.test(v)&&!/^(true|false|null|yes|no|on|off)$/i.test(v)&&!/\s$/.test(v)?v:JSON.stringify(v);
const yaml=(x,n=0)=>{const p=' '.repeat(n);return Object.entries(x).filter(([,v])=>v!==undefined&&!(Array.isArray(v)&&!v.length)).map(([k,v])=>Array.isArray(v)?v.every(i=>typeof i!=='object')?`${p}${k}: [${v.map(yamlValue).join(', ')}]`:`${p}${k}:\n${v.map(i=>`${p}  - ${yaml(i,n+4).trimStart()}`).join('\n')}`:v&&typeof v==='object'?`${p}${k}:\n${yaml(v,n+2)}`:`${p}${k}: ${yamlValue(v)}`).join('\n')};
const specOf=m=>{const c=clone(m);for(const d of c.datasets){delete d.data;d.source=d.source?.file||d.name}return c};
async function giveFile(filename,text,type){const data=new Blob([text],{type});try{const d=await window.claude?.use?.('downloads');if(d){await d.save({filename,data});return toast(`Saved ${filename}`)}}catch(e){return toast('The file was not saved')}
 if(window.claude)return toast('This view cannot save files');const a=document.createElement('a');a.href=URL.createObjectURL(data);a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)}
async function exportDoc(doc){await loadData([doc.model]);const t={};for(const d of doc.model.datasets)if(DATA.has(d.data))t[d.data]=DATA.get(d.data);await giveFile(`${doc.model.name||'model'}.studio.json`,JSON.stringify({format:'semantic-studio-project',version:1,model:doc.model,data:await pack(t)}),'application/json')}
async function importDoc(file){let x;try{x=JSON.parse(await file.text())}catch{}if(x?.format!=='semantic-studio-project'||!x.model?.datasets)throw Error('format');const t=await unpack(x.data),model=fit(x.model);for(const d of model.datasets)if(t[d.data])d.data=await keepTable(t[d.data]);const doc={id:newId('m'),model,versions:[],updated:Date.now()};DOCS.push(doc);await Store.put('models',doc.id,clone(doc));return doc}
