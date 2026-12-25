// Runs many queries through the engine and writes the answers, checked against DuckDB by engine_check.py
const fs=require('fs'),path=require('path');const [,,modelFile,dataDir,out]=process.argv;
globalThis.document={querySelector:()=>null}; // data.js looks for the server's meta tag
eval(['engine','data'].map(f=>fs.readFileSync(`${__dirname}/../ui/src/${f}.js`,'utf8')).join('\n')+';Object.assign(globalThis,{Engine,parseCsv,toTable})');
const M=JSON.parse(fs.readFileSync(modelFile)),T={};for(const d of M.datasets)T[d.name]=toTable(parseCsv(fs.readFileSync(`${dataDir}/${d.source}.csv`,'utf8'))).data;
for(const d of M.datasets)for(const c of d.columns)if(!c.expression){const t=T[d.name].cols[c.name].type;if(t!==c.type&&!(c.type==='decimal'&&t==='integer'))console.log('type',d.name,c.name,c.type,t)}
const E=Engine.open(M,n=>T[n]),res=[];let t0=Date.now(),n=0;
for(const m of M.metrics){const p=E.problem(m);if(p)console.log('PROBLEM',m.name,p.message);
 const ds=E.allowed(m);for(const period of ['all','2026','2025-Q2','2024-05'])for(const by of [null,...ds]){const f=ds.filter(d=>d!==by&&E.dimValues(d)?.length>1)[n%3];for(const filters of [[],f?[{dim:f,values:E.dimValues(f).slice(0,2)}]:null].filter(Boolean)){n++;const q={by,period,filters};try{res.push({m:m.name,q,sql:E.sql(m,q),v:[...E.query(m,q)]})}catch(e){console.log('ERR',m.name,JSON.stringify(q),e.stack.slice(0,300))}}}}
console.log(n,'queries',Date.now()-t0,'ms; extent',E.extent().map(Engine.fromDay));fs.writeFileSync(out,JSON.stringify(res));
if(process.argv[5]){const b=JSON.parse(fs.readFileSync(process.argv[5])).kpis;for(const k in b)if(Math.abs(E.value(k,{period:'2026'})-b[k])>1e-3)console.log('BASE',k,b[k],E.value(k,{period:'2026'}))}
