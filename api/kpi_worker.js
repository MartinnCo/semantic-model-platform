// Computes KPIs of published models for api/mcp_server.py with the Studio's own engine, one JSON message per line.
const fs=require('fs'),ui=`${__dirname}/../ui`;
globalThis.document={querySelector:()=>null}; // data.js looks for the server's meta tag
eval(['engine','data'].map(f=>fs.readFileSync(`${ui}/src/${f}.js`,'utf8')).join('\n')+';Object.assign(globalThis,{Engine,unpack})');
class Refusal extends Error{}
const refuse=t=>{throw new Refusal(t)},USABLE=['reviewed','certified'],KEEP=2,ROWS=200,IDENTIFYING=20;
const open=new Map,samples={}; // open: the models used last, most recent at the end

async function load({id,key,model,tables}){for(const k of ['metrics','dimensions','relationships','datasets'])model[k]??=[];const T={};
 for(const d of model.datasets){if(tables[d.data])T[d.name]=(await unpack(tables[d.data])).table;else if(d.data?.startsWith('sample:')){const [,s,table]=d.data.split(':');
   samples[s]??=await unpack(JSON.parse(fs.readFileSync(`${ui}/index.html`,'utf8').match(/<script[^>]*id="?data"?[^>]*>([\s\S]*?)<\/script>/)[1]).samples[s].data);T[d.name]=samples[s][table]}}
 open.delete(id);open.set(id,{key,M:model,T,E:Engine.open(model,n=>T[n]),values:{}});while(open.size>KEEP)open.delete(open.keys().next().value);return true}

const dimOf=(x,n)=>x.M.dimensions.find(d=>d.name===n),fieldOf=(x,k)=>{const [t,c]=k.split('.');return x.M.datasets.find(d=>d.name===t)?.columns.find(f=>f.name===c)};
// Every value of a dimension with its label. E.dimValues stops at 500 values, but a filter must be checked against all of them.
function valuesOf(x,d){if(x.values[d.name])return x.values[d.name];const [t,c]=d.column.split('.'),read=x.E.evalField(t,c),names=fieldOf(x,d.column)?.values||{},s=new Set;for(let i=0,n=x.T[t].rows;i<n;i++){const v=read(i);s.add(v==null?Engine.BLANK:String(v))}return x.values[d.name]=new Map([...s].sort().map(v=>[v,names[v]||v]))}
// A personal field may group people, such as gender, but may not point at one person, such as a name or a birth date
function identifies(x,d){if(!d.column)return false;let personal=!!fieldOf(x,d.column)?.sensitivity;Engine.walk(x.E.tree(d.column,d.column.split('.')[0]),n=>{if(n.k==='col'&&fieldOf(x,`${n.t}.${n.c}`)?.sensitivity)personal=true});return personal&&valuesOf(x,d).size>IDENTIFYING}
const dimsOf=(x,m)=>x.E.allowed(m).map(n=>dimOf(x,n)).filter(d=>!identifies(x,d));
const some=(l,n=50)=>l.slice(0,n).join(', ')+(l.length>n?` and ${l.length-n} more`:'');
const number=(m,v)=>v==null?null:+(m.unit==='%'?v*100:v).toPrecision(12);
const dates=x=>x.E.extent()?.map(Engine.fromDay)||null;

function metricOf(x,name){const m=x.M.metrics.find(m=>m.name===name&&!m.hidden),usable=x.M.metrics.filter(m=>!m.hidden&&USABLE.includes(m.status)).map(m=>m.name);
 if(!m)refuse(`There is no KPI "${name}" in this model. KPIs: ${some(usable)}`);if(!USABLE.includes(m.status))refuse(`${m.label} is ${m.status||'draft'}. Only reviewed and certified KPIs may be used: ${some(usable)}`);return m}

function describe(x,{metric}){const m=metricOf(x,metric);
 return {description:m.description||'',synonyms:m.synonyms||[],unit:m.unit||'',status:m.status,data_from:dates(x)?.[0]??null,data_to:dates(x)?.[1]??null,
  dimensions:dimsOf(x,m).map(d=>{if(d.time_grain)return {name:d.name,label:d.label,time:d.time_grain};const v=valuesOf(x,d);return {name:d.name,label:d.label,values:[...v].slice(0,50).map(([value,label])=>label===value?{value}:{value,label}),value_count:v.size}}),
  sql:x.E.sql(m,{period:'all'})}}

function query(x,{metric,period,by,filters}){const m=metricOf(x,metric),dims=dimsOf(x,m),names=some(dims.map(d=>d.name)),need=n=>dims.find(d=>d.name===n)||refuse(`${m.label} cannot be split or filtered by "${n}". Dimensions: ${names}`);
 period??=dates(x)?.[1].slice(0,4)??'all';if(period!=='all'&&!Engine.periodDays(period)||/-(00|1[3-9]|[2-9]\d)$/.test(period))refuse(`"${period}" is not a period. Use 2026, 2026-Q3, 2026-04 or all`);
 const split=by==null?null:need(by),chosen=Object.entries(filters||{}).map(([n,list])=>{const d=need(n);if(d.time_grain)refuse('Use period to choose dates, not a filter');const all=valuesOf(x,d);
  return {dim:n,values:list.map(v=>all.has(v)?v:[...all].find(([k,l])=>[k,l].some(t=>t.toLowerCase()===v.toLowerCase()))?.[0]??refuse(`${d.label} has no value "${v}". Values: ${some([...all.keys()])}`))}});
 const q={by:split?.name||null,period,filters:chosen},found=x.E.query(m,q),label=k=>split.time_grain?k:valuesOf(x,split).get(k)??k;
 const out={metric:m.name,label:m.label,unit:m.unit||'',status:m.status,period,filters:Object.fromEntries(chosen.map(f=>[f.dim,f.values])),data_to:dates(x)?.[1]??null};
 if(!split)return {...out,value:number(m,found.get('')),sql:x.E.sql(m,q)};
 const rows=[...found].map(([k,v])=>({key:k,label:label(k),value:number(m,v)})).sort(split.time_grain?(a,b)=>a.key<b.key?-1:1:(a,b)=>(b.value??-Infinity)-(a.value??-Infinity));
 return {...out,by:split.name,rows:rows.slice(0,ROWS),row_count:rows.length,truncated:rows.length>ROWS,sql:x.E.sql(m,q)}}

const JOBS={describe,query};let queue=Promise.resolve();
require('readline').createInterface({input:process.stdin}).on('line',line=>{queue=queue.then(async()=>{let out;try{const r=JSON.parse(line);if(r.job==='load')out={result:await load(r)};else{const x=open.get(r.id);if(x?.key!==r.key)out={load:true};else{open.delete(r.id);open.set(r.id,x);out={result:JOBS[r.job](x,r.args)}}}}
 catch(e){const known=e instanceof Refusal||e instanceof Engine.QueryError;if(!known)console.error(e);out=known?{refused:e.message}:{failed:true}}process.stdout.write(JSON.stringify(out)+'\n')})});
