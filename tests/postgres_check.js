// Reads the HR tables back from PostgreSQL through the running Studio and compares the 20 KPIs with kpi_baseline.json.
// Run after scripts/load_postgres.py:  node tests/postgres_check.js [server] [--save]     --save also adds the model to the Studio
const fs=require('fs'),root=`${__dirname}/..`,args=process.argv.slice(2),save=args.includes('--save'),host=args.find(a=>a!=='--save')||'localhost:5433',studio=process.env.STUDIO_URL||'http://127.0.0.1:5050';
globalThis.document={querySelector:()=>null}; // data.js looks for the server's meta tag
eval(['engine','data'].map(f=>fs.readFileSync(`${root}/ui/src/${f}.js`,'utf8')).join('\n')+';Object.assign(globalThis,{Engine,unpack})');
const M=JSON.parse(fs.readFileSync(`${root}/ui/index.html`,'utf8').match(/<script[^>]*id="?data"?[^>]*>([\s\S]*?)<\/script>/)[1]).samples.hr.model,{kpis,report_date}=JSON.parse(fs.readFileSync(`${root}/kpi_baseline.json`));
const connection={id:'c-hr-postgresql',type:'postgresql',name:'PostgreSQL',host,database:'semantic_model_platform',user:'postgres',secret:'STUDIO_DB_PASSWORD'};
async function ask(path,body,method='POST'){const r=await fetch(`${studio}/api/${path}`,{method,headers:{'X-Studio':'1','Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok)throw Error(`${path}: ${(await r.json().catch(()=>({}))).error||r.status}`);return r.status===204?null:r.json()}
(async()=>{const T={},packed={};
 for(const d of M.datasets){const table=d.source,r=await ask('sources/read',{connection,schema:'public',table});T[d.name]=(await unpack(r.data)).table;packed[d.data=`t-hr-postgresql-${d.name}`]=r.data;
  d.source={type:'postgresql',connection:connection.id,schema:'public',table,file:`public.${table}`,at:new Date().toISOString().slice(0,10)}}
 const E=Engine.open(M,n=>T[n]),period=report_date.slice(0,4);let wrong=0;
 for(const k in kpis){const v=E.value(k,{period}),same=Math.abs(v-kpis[k])<=1e-3;wrong+=!same;console.log(same?'same     ':'DIFFERENT',k,kpis[k],v)}
 console.log(`${Object.keys(kpis).length} KPIs checked, ${wrong} different`);if(wrong)process.exitCode=1;
 else if(save){for(const k in packed)await ask(`store/tables/${k}`,packed[k],'PUT');M.label='HR management (PostgreSQL)';M.name='hr_postgresql';M.connections=[connection];await ask('store/models/m-hr-postgresql',{id:'m-hr-postgresql',model:M,versions:[],updated:Date.now()},'PUT');console.log('Saved in the Studio as',M.label)}
})().catch(e=>{console.error(e.message);process.exitCode=1});
