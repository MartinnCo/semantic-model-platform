/* ---------- query engine ----------
   Computes any metric of any model from columnar tables, and writes the matching SQL (DuckDB dialect).
   Nothing in this file knows about a particular model. A table is {rows, cols: {name: {type, v, dict?}}}:
   strings are codes into dict (-1 is empty), dates are days since 1970, numbers and dates use NaN for empty. */
const Engine=(()=>{
const DAY=864e5,BLANK='(blank)',CLOSED='You do not have access to',FEW=5;
class QueryError extends Error{constructor(code,message,at={}){super(message);this.code=code;this.at=at}}
const fail=(code,message,at)=>{throw new QueryError(code,message,at)};
const toDay=s=>{const m=/^(\d{4})-(\d\d)-(\d\d)/.exec(s);if(!m)return NaN;const d=Date.UTC(+m[1],m[2]-1,+m[3]),x=new Date(d);return x.getUTCMonth()===m[2]-1&&x.getUTCDate()===+m[3]?d/DAY:NaN};
const fromDay=n=>{const d=new Date(n*DAY);return isNaN(d)?null:d.toISOString().slice(0,10)};
const bucketCache={year:new Map,quarter:new Map,month:new Map};
const bucket=(day,grain)=>{const c=bucketCache[grain];let k=c.get(day);if(k===undefined){const s=fromDay(day);k=grain==='year'?s.slice(0,4):grain==='month'?s.slice(0,7):`${s.slice(0,4)}-Q${Math.ceil(+s.slice(5,7)/3)}`;c.set(day,k)}return k};
const addMonths=(day,n)=>{const d=new Date(day*DAY),t=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+n);const last=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate();d.setUTCDate(Math.min(t,last));return d/DAY};
// Any period text (2026, 2026-Q3, 2026-04) as its first and last day
const periodDays=p=>{if(!p||p==='all')return null;let m;if(m=/^(\d{4})$/.exec(p))return [Date.UTC(+m[1],0,1)/DAY,Date.UTC(+m[1],11,31)/DAY];if(m=/^(\d{4})-Q([1-4])$/.exec(p))return [Date.UTC(+m[1],m[2]*3-3,1)/DAY,Date.UTC(+m[1],m[2]*3,0)/DAY];if(m=/^(\d{4})-(\d\d)$/.exec(p))return [Date.UTC(+m[1],m[2]-1,1)/DAY,Date.UTC(+m[1],+m[2],0)/DAY];return null};
const cell=(col,i)=>{const x=col.v[i];return col.dict?(x<0?null:col.dict[x]):x!==x?null:col.type==='date'?fromDay(x):x};

/* expressions: the part of SQL that filters and calculated fields need */
const KEYWORDS=/^(and|or|not|in|is|null|between|date|interval|month|months|year|years|day|days)$/i,FUNCTIONS={abs:'number',round:'number',year:'number',month:'number',coalesce:null,lower:'string',upper:'string'};
function parse(text){const tokens=[];const re=/\s*(?:('(?:[^']|'')*')|(\d+(?:\.\d+)?)|([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)|(<>|!=|<=|>=|[-+*\/()=<>,]))/y;let at=0;const src=String(text).trim();
 while(at<src.length){re.lastIndex=at;const m=re.exec(src);if(!m)fail('syntax',`Cannot read "${src.slice(at,at+12)}"`);at=re.lastIndex;tokens.push(m[1]!=null?{t:'str',v:m[1].slice(1,-1).replace(/''/g,"'")}:m[2]!=null?{t:'num',v:+m[2]}:m[3]!=null?KEYWORDS.test(m[3])?{t:'kw',v:m[3].toLowerCase()}:{t:'id',v:m[3]}:{t:'op',v:m[4]==='!='?'<>':m[4]})}
 let i=0;const peek=(t,v)=>tokens[i]?.t===t&&(v==null||tokens[i].v===v),take=(t,v)=>peek(t,v)?tokens[i++]:null,need=(t,v,what)=>take(t,v)||fail('syntax',`Expected ${what||v}${tokens[i]?` before "${tokens[i].v}"`:' at the end'}`);
 const or=()=>{let a=and();while(take('kw','or'))a={k:'or',a,b:and()};return a},and=()=>{let a=not();while(take('kw','and'))a={k:'and',a,b:not()};return a},not=()=>take('kw','not')?{k:'not',a:not()}:compare();
 const compare=()=>{const a=add();if(tokens[i]?.t==='op'&&['=','<>','<','<=','>','>='].includes(tokens[i].v))return {k:'cmp',op:tokens[i++].v,a,b:add()};
  if(take('kw','is')){const neg=!!take('kw','not');need('kw','null');return {k:'null',a,neg}}const neg=!!take('kw','not');
  if(take('kw','in')){need('op','(');const list=[add()];while(take('op',','))list.push(add());need('op',')');return {k:'in',a,list,neg}}
  if(take('kw','between')){const lo=add();need('kw','and');const hi=add(),x={k:'and',a:{k:'cmp',op:'>=',a,b:lo},b:{k:'cmp',op:'<=',a,b:hi}};return neg?{k:'not',a:x}:x}if(neg)fail('syntax','Expected IN or BETWEEN after NOT');return a};
 const add=()=>{let a=mul();while(peek('op','+')||peek('op','-')){const op=tokens[i++].v;a={k:'bin',op,a,b:mul()}}return a},mul=()=>{let a=unary();while(peek('op','*')||peek('op','/')){const op=tokens[i++].v;a={k:'bin',op,a,b:unary()}}return a},unary=()=>take('op','-')?{k:'neg',a:unary()}:atom();
 const atom=()=>{let x;if(x=take('num'))return {k:'num',v:x.v};if(x=take('str'))return {k:'str',v:x.v};if(take('kw','null'))return {k:'nil'};if(take('kw','date')){x=need('str',null,'a date in quotes');const v=toDay(x.v);if(v!==v)fail('syntax',`${x.v} is not a date`);return {k:'date',v}}
  if(take('kw','interval')){const n=take('num')?.v??+need('str',null,'a number').v,u=need('kw',null,'DAY, MONTH or YEAR').v.replace(/s$/,'');if(!['day','month','year'].includes(u))fail('syntax','Use DAY, MONTH or YEAR in an interval');return {k:'interval',n,u}}
  if(take('op','(')){const a=or();need('op',')');return a}
  if(tokens[i]?.t==='kw'&&['year','month'].includes(tokens[i].v)&&tokens[i+1]?.v==='('||tokens[i]?.t==='id'&&tokens[i+1]?.v==='('){const f=tokens[i].v.toLowerCase();if(!(f in FUNCTIONS))fail('syntax',`${f} is not supported. Use ${Object.keys(FUNCTIONS).join(', ')}`);i+=2;const args=[or()];while(take('op',','))args.push(or());need('op',')');return {k:'fn',f,args}}
  if(x=take('id')){const p=x.v.split('.');return {k:'col',t:p.length>1?p[0]:null,c:p.at(-1)}}fail('syntax',tokens[i]?`"${tokens[i].v}" is not expected here`:'The expression is not finished')};
 if(!tokens.length)fail('syntax','The expression is empty');const tree=or();if(i<tokens.length)fail('syntax',`"${tokens[i].v}" is not expected here`);return tree}
const kids=n=>[n.a,n.b,...(n.list||[]),...(n.args||[])].filter(Boolean);
const mapTree=(n,f)=>{const r=f(n);if(r)return r;const o={...n};for(const k of ['a','b'])if(n[k])o[k]=mapTree(n[k],f);if(n.list)o.list=n.list.map(x=>mapTree(x,f));if(n.args)o.args=n.args.map(x=>mapTree(x,f));return o};
const walk=(n,f)=>{f(n);kids(n).forEach(x=>walk(x,f))};
const RESERVED=new Set('all and any as asc between by case cast check column create cross default desc distinct do else end except false for foreign from full grant group having in inner into is join lateral left like limit natural not null offset on or order outer primary references right select table then to true union unique user using when where window with'.split(' '));
const id=n=>/^[a-z_][a-z0-9_]*$/.test(n)&&!RESERVED.has(n)?n:`"${n.replace(/"/g,'""')}"`,ref=(t,c)=>`${id(t)}.${id(c)}`,lit=s=>`'${String(s).replace(/'/g,"''")}'`;
let plain=false;
const print=n=>{const p=x=>['bin','and','or','cmp','not','in','null'].includes(x.k)?`(${print(x)})`:print(x);switch(n.k){case'num':return String(n.v);case'str':return lit(n.v);case'nil':return 'NULL';case'date':return `DATE '${fromDay(n.v)}'`;case'interval':return `INTERVAL ${n.n} ${n.u.toUpperCase()}`;case'col':return ref(n.t,n.c);case'raw':return n.sql;case'neg':return `-${p(n.a)}`;
 case'bin':return n.op==='/'&&!plain?`${p(n.a)} * 1.0 / NULLIF(${print(n.b)}, 0)`:`${p(n.a)} ${n.op} ${p(n.b)}`;case'cmp':return `${p(n.a)} ${n.op} ${p(n.b)}`;case'and':return `${n.a.k==='or'?p(n.a):print(n.a)} AND ${n.b.k==='or'?p(n.b):print(n.b)}`;case'or':return `${print(n.a)} OR ${print(n.b)}`;case'not':return `NOT ${p(n.a)}`;
 case'in':return `${p(n.a)} ${n.neg?'NOT ':''}IN (${n.list.map(print).join(', ')})`;case'null':return `${p(n.a)} IS ${n.neg?'NOT ':''}NULL`;case'fn':return `${n.f.toUpperCase()}(${n.args.map(print).join(', ')})`}};
// The same expression as people write it, without the division guard SQL needs
const text=n=>{plain=true;try{return print(n)}finally{plain=false}};
// Conditions joined with AND, one by one
const split=s=>{if(!s?.trim())return [];const out=[],go=n=>n.k==='and'?(go(n.a),go(n.b)):out.push(n);go(parse(s));return out};
const AGGS={count:'Count',count_distinct:'Distinct count',sum:'Sum',avg:'Average',min:'Lowest',max:'Highest'};

/* one instance per model; tables is a function from dataset name to its data.
   closed: tables ("t") and fields ("t.c") this person has no access to. Anything that reads one is refused; only joins may still use its keys
   rows: {"t.c": values}, the only rows this person sees. Every KPI is filtered by them, or refused when it cannot be
   people: {table: the field that tells people apart}. Figures of these tables about fewer than FEW people come back as NaN, which stands for "hidden" */
function open(model,tables,lost=new Set,closed=new Set,{rows={},people={}}={}){
 const sets=Object.fromEntries(model.datasets.map(d=>[d.name,d])),metrics=Object.fromEntries(model.metrics.map(m=>[m.name,m])),dims=Object.fromEntries(model.dimensions.map(d=>[d.name,d])),memo=new Map,once=(k,f)=>{if(!memo.has(k))memo.set(k,f());return memo.get(k)};
 const field=(t,c)=>sets[t]?.columns.find(x=>x.name===c),label=t=>sets[t]?.label||t;
 const data=t=>tables(t)||fail('missing',`Table ${label(t)} has no data`,{table:t});
 const noField=(t,c)=>closed.has(`${t}.${c}`)?fail('closed',`${CLOSED} ${field(t,c)?.label||c} in ${label(t)}`,{field:`${t}.${c}`}):fail('missing',`Field ${c} is no longer in ${label(t)}`,{field:`${t}.${c}`}),col=(t,c)=>data(t).cols[c]||noField(t,c);
 // Replace calculated fields by their expression, and check that every field exists
 const expand=(tree,home,seen=[])=>mapTree(tree,n=>{if(n.k!=='col')return;const t=n.t||home,k=`${t}.${n.c}`,f=field(t,n.c);if(!sets[t])fail('missing',`Table ${t} is not in the model`,{table:t});if(!f)fail('missing',`Field ${n.c} is not in ${label(t)}`,{field:k});if(closed.has(k))noField(t,n.c);
  if(f.expression){if(seen.includes(k))fail('cycle',`Calculated field ${f.label} refers to itself`,{field:k});return expand(parse(f.expression),t,[...seen,k])}if(lost.has(k)||!data(t).cols[n.c])fail('missing',`Field ${f.label} is no longer in the source of ${label(t)}`,{field:k});return {k:'col',t,c:n.c}});
 const typed=n=>{switch(n.k){case'num':case'neg':return 'number';case'str':return 'string';case'date':return 'date';case'interval':return 'interval';case'nil':return 'nil';case'col':{const t=field(n.t,n.c)?.type;return t==='integer'||t==='decimal'?'number':t}case'fn':return FUNCTIONS[n.f]||typed(n.args[0]);case'bin':{const a=typed(n.a),b=typed(n.b);if(a==='date'&&b==='date'&&n.op==='-')return 'number';if((a==='date'||b==='date')&&'+-'.includes(n.op))return 'date';for(const x of [a,b])if(x!=='number'&&x!=='nil')fail('type',`${n.op} needs numbers, not ${x==='string'?'text':x} values`);return 'number'}default:return 'boolean'}};
 // Text compared with a date is read as a date; other mixed comparisons are refused
 const settle=tree=>mapTree(tree,n=>{const pair=(a,b)=>{const x=typed(a);if(x==='date'&&b.k==='str'){const v=toDay(b.v);if(v!==v)fail('type',`${b.v} is not a date. Write it as 2026-12-31`);return {k:'date',v}}const y=typed(b);if(x!==y&&x!=='nil'&&y!=='nil')fail('type',`Cannot compare ${x==='string'?'text':x} with ${y==='string'?'text':y}`);return b};if(n.k==='cmp'){const a=settle(n.a),b=settle(n.b),c=pair(a,b);return {...n,a:c===b?pair(b,a):a,b:c}}if(n.k==='in')return {...n,a:settle(n.a),list:n.list.map(x=>pair(n.a,settle(x)))}});
 const tree=(text,home)=>once(`tree|${home}|${text}`,()=>{const x=settle(expand(parse(text),home));typed(x);walk(x,n=>{if(n.k==='bin')typed(n)});return x});
 const column=k=>{const t=k.split('.')[0];return tree(k,t)};

 /* joins: only along paths where one row finds at most one match */
 const unique=(t,cols)=>once(`unique|${t}|${cols}`,()=>{const d=data(t),seen=new Set,cs=cols.map(c=>col(t,c));for(let i=0;i<d.rows;i++){const k=cs.length===1?cs[0].v[i]:cs.map(c=>c.v[i]).join('|');if(cs.length===1&&(k!==k||cs[0].dict&&k<0))continue;if(seen.has(k))return false;seen.add(k)}return true});
 const active=(from,use)=>{const out=[];for(const r of model.relationships){const on=r.default!==false||use.includes(r.name);if(on&&r.from===from)out.push({r,to:r.to,fc:r.from_columns,tc:r.to_columns});else if(on&&r.to===from&&r.cardinality==='one_to_one')out.push({r,to:r.from,fc:r.to_columns,tc:r.from_columns})}return out.filter(e=>!out.some(o=>o!==e&&o.to===e.to&&use.includes(o.r.name)&&!use.includes(e.r.name)))};
 const path=(from,to,use=[])=>once(`path|${from}|${to}|${use}`,()=>{if(from===to)return [];let level=[[from,[]]],seen=new Set([from]);let blocked=null;while(level.length){const next=[],found=[];for(const [t,p] of level)for(const e of active(t,use)){if(seen.has(e.to)||e.to!==to&&e.tc.some(c=>closed.has(`${e.to}.${c}`)&&!data(e.to).cols[c]))continue;if(e.r.cardinality==='many_to_many'||!unique(e.to,e.tc)){if(e.to===to)blocked=e;continue}const step=[...p,{...e,from:t}];(e.to===to?found:next).push(e.to===to?step:[e.to,step])}
   if(found.length>1)fail('ambiguous',`There are ${found.length} default paths from ${label(from)} to ${label(to)}`,{rel:found.at(-1).at(-1).r.name});if(found.length)return found[0];next.forEach(x=>seen.add(x[0]));level=next}
  if(blocked)fail('fanout',`Joining ${label(blocked.r.from)} to ${label(blocked.r.to)} would count rows more than once`,{rel:blocked.r.name});fail('nopath',`${label(from)} is not joined to ${label(to)}`,{table:to,from})});
 const link=e=>once(`link|${e.from}|${e.to}|${e.fc}|${e.tc}`,()=>{const a=data(e.from),b=data(e.to),out=new Int32Array(a.rows).fill(-1),ac=e.fc.map(c=>col(e.from,c)),bc=e.tc.map(c=>col(e.to,c)),key=(cs,i)=>{let k='';for(const c of cs){const v=cell(c,i);if(v==null)return null;k+='|'+v}return k};
  if(ac.length===1&&ac[0].dict&&bc[0].dict){const at=new Map;for(let i=0;i<b.rows;i++)if(bc[0].v[i]>=0)at.set(bc[0].dict[bc[0].v[i]],i);const to=ac[0].dict.map(s=>at.get(s)??-1),v=ac[0].v;for(let i=0;i<a.rows;i++)if(v[i]>=0)out[i]=to[v[i]]}
  else if(ac.length===1&&!ac[0].dict&&!bc[0].dict){const at=new Map;for(let i=0;i<b.rows;i++)at.set(bc[0].v[i],i);const v=ac[0].v;for(let i=0;i<a.rows;i++)if(v[i]===v[i])out[i]=at.get(v[i])??-1}
  else{const at=new Map;for(let i=0;i<b.rows;i++){const k=key(bc,i);if(k!=null)at.set(k,i)}for(let i=0;i<a.rows;i++){const k=key(ac,i);if(k!=null)out[i]=at.get(k)??-1}}return out});
 const rowMap=(home,t,use)=>t===home?null:once(`map|${home}|${t}|${use}`,()=>path(home,t,use).map(link).reduce((p,q)=>p?p.map(i=>i<0?-1:q[i]):q,null));

 /* turn an expression into a function of the row number */
 const compile=(n,home,use=[])=>{const c=x=>compile(x,home,use);switch(n.k){case'num':case'str':case'date':return ()=>n.v;case'nil':return ()=>null;
  case'col':{const col=data(n.t).cols[n.c],m=rowMap(home,n.t,use),{v,dict}=col;if(dict)return m?i=>{const j=m[i];return j<0||v[j]<0?null:dict[v[j]]}:i=>v[i]<0?null:dict[v[i]];return m?i=>{const j=m[i];if(j<0)return null;const x=v[j];return x===x?x:null}:i=>{const x=v[i];return x===x?x:null}}
  case'neg':{const a=c(n.a);return i=>{const x=a(i);return x==null?null:-x}}
  case'bin':{const a=c(n.a);if(n.b.k==='interval'){const s=n.op==='-'?-1:1,q=n.b.n*s;return n.b.u==='day'?i=>{const x=a(i);return x==null?null:x+q}:i=>{const x=a(i);return x==null?null:addMonths(x,n.b.u==='year'?q*12:q)}}const b=c(n.b),f={'+':(x,y)=>x+y,'-':(x,y)=>x-y,'*':(x,y)=>x*y,'/':(x,y)=>y===0?null:x/y}[n.op];return i=>{const x=a(i),y=b(i);return x==null||y==null?null:f(x,y)}}
  case'cmp':{const a=c(n.a),b=c(n.b),f={'=':(x,y)=>x===y,'<>':(x,y)=>x!==y,'<':(x,y)=>x<y,'<=':(x,y)=>x<=y,'>':(x,y)=>x>y,'>=':(x,y)=>x>=y}[n.op];return i=>{const x=a(i),y=b(i);return x==null||y==null?null:f(x,y)}}
  case'in':{const a=c(n.a),s=new Set(n.list.map(x=>c(x)(0)));return i=>{const x=a(i);return x==null?null:s.has(x)!==n.neg}}
  case'null':{const a=c(n.a);return i=>(a(i)==null)!==n.neg}
  case'and':{const a=c(n.a),b=c(n.b);return i=>{const x=a(i);if(x===false)return false;const y=b(i);return y===false?false:x==null||y==null?null:true}}
  case'or':{const a=c(n.a),b=c(n.b);return i=>{const x=a(i);if(x===true)return true;const y=b(i);return y===true?true:x==null||y==null?null:false}}
  case'not':{const a=c(n.a);return i=>{const x=a(i);return x==null?null:!x}}
  case'fn':{const g=n.args.map(c);if(n.f==='coalesce')return i=>{for(const x of g){const v=x(i);if(v!=null)return v}return null};const f={abs:Math.abs,round:(x,d=0)=>{const p=10**d;return Math.sign(x)*Math.round(Math.abs(x)*p+1e-9)/p},year:x=>+fromDay(x).slice(0,4),month:x=>+fromDay(x).slice(5,7),lower:x=>x.toLowerCase(),upper:x=>x.toUpperCase()}[n.f];return i=>{const a=g.map(x=>x(i));return a[0]==null?null:f(...a)}}
  default:fail('syntax','An interval can only be added to a date')}};

 /* metrics */
 const metric=n=>metrics[n]||fail('missing',`KPI ${n} does not exist`,{metric:n});
 const parts=m=>m.type==='derived'?(()=>{const s=new Set;walk(parse(m.expression||''),n=>{if(n.k==='col')s.add(n.c)});return [...s]})():m.type==='ratio'?[m.numerator,m.denominator]:m.type==='average_over_periods'?[m.metric]:[];
 const guard=(m,seen=[])=>{if(seen.includes(m.name))fail('cycle',`${m.label} refers to itself`,{metric:m.name});if(m.type!=='simple')parts(m).forEach(n=>guard(metric(n),[...seen,m.name]))};
 const leaves=m=>m.type==='simple'?[m]:parts(m).flatMap(n=>leaves(metric(n)));
 const fills=m=>m.type==='simple'?['count','count_distinct','sum'].includes(m.agg):m.type==='ratio'?false:parts(m).every(n=>fills(metric(n)));
 const timeOf=t=>{const d=sets[t]||fail('missing',`Table ${t} is not in the model`,{table:t});if(!d.time_column)return null;const f=field(t,d.time_column);if(!f)return null;if(f.type!=='date')return null;return column(`${t}.${d.time_column}`)};
 const dimension=(name,m)=>{const d=dims[name]||fail('missing',`Dimension ${name} does not exist`,{dimension:name});if(d.time_grain){const t=timeOf(m.dataset);if(!t)fail('notime',`${label(m.dataset)} has no date field, so it cannot be split by ${d.label}`,{table:m.dataset});return {grain:d.time_grain,node:t}}return {node:column(d.column)}};
 const measure=m=>m.agg==='count'&&!m.column?null:column(`${m.dataset}.${m.column}`);
 const condition=m=>m.filter?.trim()?tree(m.filter,m.dataset):null;
 const span=p=>Array.isArray(p)?p:periodDays(p);
 // The filters nobody can remove
 const limits=(home,use=[])=>Object.entries(rows).map(([k,values])=>{const [t,c]=k.split('.');col(t,c);if(!values.length)fail('closed',`${CLOSED} any rows of this model`);if(attempt(()=>path(home,t,use)))fail('closed',`${CLOSED} ${label(home)}: your rows are chosen by ${field(t,c)?.label||c}, which is not joined to it`,{table:home});return [{node:{k:'col',t,c}},values]});
 // The value of a dimension in a row, as text
 const wording=(x,home,use)=>{const f=compile(x.node,home,use),date=typed(x.node)==='date';return i=>{const v=f(i);return v==null?BLANK:x.grain?bucket(v,x.grain):date?fromDay(v):String(v)}};
 /* Which groups to hide: those with fewer than FEW people, those named in "also", and the next smallest ones until nobody can subtract the visible groups from the total */
 const tooFew=(sizes,also=new Set)=>{const hide=new Set;let n=0;for(const [k,size] of sizes.filter(x=>x[1]).sort((a,b)=>also.has(b[0])-also.has(a[0])||a[1]-b[1])){if(size>=FEW&&!also.has(k)&&(!hide.size||hide.size>1&&n>=FEW))break;hide.add(k);n+=size}return hide};

 function simple(m,q){const home=m.dataset;if(closed.has(home))fail('closed',`${CLOSED} ${label(home)}`,{table:home});const use=m.use_relationships||[],d=data(home),n=d.rows,time=timeOf(home),tf=time&&compile(time,home,use),range=span(q.period),cond=condition(m),cf=cond&&(typed(cond)==='boolean'?compile(cond,home,use):fail('type','A condition must be true or false')),mn=measure(m),mf=mn&&compile(mn,home,use),agg=m.agg||'count';
  if(mn&&['sum','avg'].includes(agg)&&typed(mn)!=='number')fail('type',`${AGGS[agg]} needs a number, but ${field(home,m.column).label} is ${typed(mn)==='string'?'text':'a '+typed(mn)}`,{metric:m.name});
  const by=q.by&&dimension(q.by,m),key=by?wording(by,home,use):()=>'';
  const must=limits(home,use),fs=[...must,...chosen(m,q)].map(([x,values])=>({word:wording(x,home,use),on:new Set(values.map(String))}));
  // For each group: its people, and per filter the people behind every value of it, because a filter is also a way to split
  const who=people[home]&&(col(home,people[home]),compile({k:'col',t:home,c:people[home]},home)),crowd=new Map,put=(map,k,p)=>{let s=map.get(k);if(!s)map.set(k,s=new Set);s.add(p)};
  const meet=(k,i,miss)=>{const p=who(i);if(p==null)return;let c=crowd.get(k);if(!c)crowd.set(k,c={all:new Set,split:fs.map(()=>new Map)});if(miss<0)c.all.add(p);for(let j=must.length;j<fs.length;j++)if(miss<0||miss===j)put(c.split[j],fs[j].word(i),p)};
  // Snapshot tables: keep only the last date inside the period, or inside each time bucket
  const last=new Map,snap=tf&&m.time_behavior==='end_of_period';if(snap)for(let i=0;i<n;i++){const t=tf(i);if(t==null||range&&(t<range[0]||t>range[1]))continue;const b=by?.grain?bucket(t,by.grain):'';if(!(last.get(b)>=t))last.set(b,t)}
  const acc=new Map;for(let i=0;i<n;i++){let t;if(tf&&(range||snap)){t=tf(i);if(t==null||range&&(t<range[0]||t>range[1]))continue;if(snap&&last.get(by?.grain?bucket(t,by.grain):'')!==t)continue}
   if(cf&&cf(i)!==true)continue;let miss=-1,skip=false;for(let j=0;j<fs.length;j++)if(!fs[j].on.has(fs[j].word(i))){if(!who||j<must.length||miss>=0){skip=true;break}miss=j}if(skip)continue;const k=key(i);if(who&&(!mf||mf(i)!=null))meet(k,i,miss);if(miss>=0)continue;let a=acc.get(k);if(!a)acc.set(k,a={n:0,s:0,lo:Infinity,hi:-Infinity,set:agg==='count_distinct'?new Set:null});
   if(!mf){a.n++;continue}const v=mf(i);if(v==null)continue;a.n++;if(a.set)a.set.add(v);else if(agg==='sum'||agg==='avg')a.s+=v;else if(agg==='min'){if(v<a.lo)a.lo=v}else if(agg==='max'&&v>a.hi)a.hi=v}
  if(!by&&!acc.size)acc.set('',{n:0,s:0,set:new Set});const s=m.scale||1,out=new Map;for(const [k,a] of acc)out.set(k,agg==='count'?a.n/s:agg==='count_distinct'?a.set.size/s:!a.n?null:(agg==='sum'?a.s:agg==='avg'?a.s/a.n:agg==='min'?a.lo:a.hi)/s);
  if(who){const sizes=m=>[...m].map(([k,s])=>[k,s.size]),part=new Set; // part: groups whose filter takes some of the hidden values and leaves others, which would give them away
   for(const [k,c] of crowd)c.split.forEach((s,j)=>{const h=[...tooFew(sizes(s))],n=h.filter(v=>fs[j].on.has(v)).length;if(n&&n<h.length)part.add(k)});for(const k of tooFew([...crowd].map(([k,c])=>[k,c.all.size]),part))out.set(k,NaN)}
  return out}
 const chosen=(m,q)=>(q.filters||[]).filter(f=>f.values?.length).map(f=>[dimension(f.dim,m),f.values]);
 const months=(t,range)=>once(`months|${t}|${range}`,()=>{const tn=timeOf(t)||fail('notime',`${label(t)} has no date field`,{table:t}),f=compile(tn,t),s=new Set,days=new Set;for(let i=0;i<data(t).rows;i++){const x=f(i);if(x!=null&&!days.has(x)&&(!range||x>=range[0]&&x<=range[1])){days.add(x);s.add(bucket(x,'month'))}}return [...s].sort()});
 function evaluate(m,q){if(m.type==='simple')return simple(m,q);const some=n=>{const x=metric(n);return [evaluate(x,q),fills(x)?0:null]};
  if(m.type==='ratio'){const [a,az]=some(m.numerator),[b]=some(m.denominator),out=new Map;for(const [k,v] of b){const x=a.get(k)??az;out.set(k,v!==v||x!==x?NaN:!v||x==null?null:x/v)}return out}
  if(m.type==='average_over_periods'){const base=metric(m.metric);if(base.type!=='simple')fail('type',`${m.label} can only average a direct KPI`,{metric:m.name});const range=span(q.period),grain=q.by&&dims[q.by]?.time_grain,list=months(base.dataset,range),sum=new Map,count=new Map;if(grain)dimension(q.by,base);
   for(const mo of list){let r=periodDays(mo);if(range)r=[Math.max(r[0],range[0]),Math.min(r[1],range[1])];const b=grain&&bucket(r[0],grain);if(grain)count.set(b,(count.get(b)||0)+1);for(const [k,v] of simple(base,{...q,by:grain?null:q.by,period:r}))sum.set(grain?b:k,(sum.get(grain?b:k)||0)+(v??0))}
   if(!q.by&&!list.length)return new Map([['',null]]);return new Map([...sum].map(([k,v])=>[k,v/(grain?count.get(k):list.length)]))}
  const node=parse(m.expression),vals=Object.fromEntries(parts(m).map(n=>[n,some(n)])),keys=new Set(Object.values(vals).flatMap(v=>[...v[0].keys()]));
  const calc=(n,k)=>{if(n.k==='num')return n.v;if(n.k==='neg'){const x=calc(n.a,k);return x==null?null:-x}if(n.k==='col'){const [v,z]=vals[n.c];return v.get(k)??z}if(n.k!=='bin')fail('syntax','A formula can use KPI names, numbers, + - * / and brackets',{metric:m.name});const x=calc(n.a,k),y=calc(n.b,k);return x!==x||y!==y?NaN:x==null||y==null?null:n.op==='+'?x+y:n.op==='-'?x-y:n.op==='*'?x*y:y===0?null:x/y};
  return new Map([...keys].map(k=>[k,calc(node,k)]))}
 // The same question always returns the same object, so screens can ask freely
 const query=(m,q={})=>{if(typeof m==='string')m=metric(m);return once(`q|${JSON.stringify([m,m.type==='simple'?0:leaves(m)])}|${q.by||''}|${JSON.stringify(q.filters||0)}|${q.period||''}`,()=>{guard(m);return evaluate(m,q)})};
 const value=(m,q={})=>query(m,{...q,by:null}).get('')??null;

 /* SQL */
 const pad=(s,n=2)=>s.split('\n').map(l=>' '.repeat(n)+l).join('\n'),grainSql=(t,g)=>g==='year'?`strftime(${t}, '%Y')`:g==='month'?`strftime(${t}, '%Y-%m')`:`strftime(${t}, '%Y') || '-Q' || quarter(${t})`;
 const dimSql=x=>{const s=print(x.node),k=typed(x.node);return x.grain?`COALESCE(${grainSql(s,x.grain)}, '${BLANK}')`:x.node.k==='col'&&k==='string'?`COALESCE(${s}, '${BLANK}')`:`COALESCE(CAST(${s} AS VARCHAR), '${BLANK}')`};
 const between=(t,r)=>`${t} BETWEEN DATE '${fromDay(r[0])}' AND DATE '${fromDay(r[1])}'`;
 function joins(home,use,nodes){const need=new Set,lines=[],done=new Set([home]);nodes.forEach(n=>n&&walk(n,x=>x.k==='col'&&need.add(x.t)));for(const t of need)for(const e of path(home,t,use))if(!done.has(e.to)){done.add(e.to);lines.push(`LEFT JOIN ${id(e.to)} ON ${e.fc.map((c,i)=>`${ref(e.from,c)} = ${ref(e.to,e.tc[i])}`).join(' AND ')}`)}return lines}
 function sql(m,q={},monthly){if(typeof m==='string')m=metric(m);const range=span(q.period);
  if(m.type==='simple'){const home=m.dataset,use=m.use_relationships||[],time=timeOf(home),by=q.by&&dimension(q.by,m),fs=[...limits(home,use),...chosen(m,q)],mn=measure(m),cond=condition(m),x=mn?print(mn):'*',agg=m.agg==='count_distinct'?`COUNT(DISTINCT ${x})`:`${(m.agg||'count').toUpperCase()}(${x})`,t=time&&print(time),w=[],snap=time&&m.time_behavior==='end_of_period';
   if(snap){const inner=(time.k==='col'?print({...time,t:'s'}):t),g=monthly?'month':by?.grain;w.push(g?`${t} IN (SELECT MAX(${inner}) FROM ${id(home)} s${range?` WHERE ${between(inner,range)}`:''} GROUP BY ${grainSql(inner,g)})`:`${t} = (SELECT MAX(${inner}) FROM ${id(home)} s${range?` WHERE ${between(inner,range)}`:''})`)}else if(time&&range)w.push(between(t,range));
   if(cond)w.push(cond.k==='or'?`(${print(cond)})`:print(cond));for(const [d,v] of fs)w.push(`${dimSql(d)} IN (${v.map(lit).join(', ')})`);
   const gs=[...(monthly?[grainSql(t,'month')]:[]),...(by?[dimSql(by)]:[])];
   return [`SELECT ${by?dimSql(by):"'All'"} AS dimension, ${agg}${m.scale&&m.scale!==1?` * 1.0 / ${m.scale}`:''} AS value`,`FROM ${id(home)}`,...joins(home,use,[mn,cond,by?.node,time,...fs.map(f=>f[0].node)]),...w.map((c,i)=>`${i?'  AND':'WHERE'} ${c}`),...(gs.length?[`GROUP BY ${gs.join(', ')}`]:[])].join('\n')}
  if(m.type==='ratio'){const a=metric(m.numerator);return `SELECT base.dimension, ${fills(a)?'COALESCE(part.value, 0)':'part.value'} * 1.0 / NULLIF(base.value, 0) AS value\nFROM (\n${pad(sql(m.denominator,q))}\n) base\nLEFT JOIN (\n${pad(sql(a,q))}\n) part ON part.dimension = base.dimension`}
  if(m.type==='average_over_periods'){const base=metric(m.metric),t=print(timeOf(base.dataset)),g=q.by&&dims[q.by].time_grain,w=range?` WHERE ${between(t,range)}`:'';return g?`SELECT total.dimension, total.value * 1.0 / months.n AS value\nFROM (\n  SELECT dimension, SUM(value) AS value FROM (\n${pad(sql(base,q,true),4)}\n  ) monthly GROUP BY dimension\n) total\nJOIN (SELECT ${grainSql(t,g)} AS dimension, COUNT(DISTINCT ${grainSql(t,'month')}) AS n FROM ${id(base.dataset)}${w} GROUP BY 1) months ON months.dimension = total.dimension`:`SELECT dimension, SUM(value) * 1.0 / (SELECT COUNT(DISTINCT ${grainSql(t,'month')}) FROM ${id(base.dataset)}${w}) AS value\nFROM (\n${pad(sql(base,q,true))}\n) monthly\nGROUP BY dimension`}
  const ns=parts(m),alias=n=>`k${ns.indexOf(n)+1}`,node=mapTree(parse(m.expression),n=>n.k==='col'?{k:'raw',sql:fills(metric(n.c))?`COALESCE(${alias(n.c)}.value, 0)`:`${alias(n.c)}.value`}:null);
  return `SELECT dimension, ${print(node)} AS value\nFROM (\n${pad(sql(ns[0],q))}\n) ${alias(ns[0])}${ns.slice(1).map(n=>`\nFULL JOIN (\n${pad(sql(n,q))}\n) ${alias(n)} USING (dimension)`).join('')}`}

 /* what a metric depends on */
 const attempt=f=>{try{f();return null}catch(e){if(e instanceof QueryError)return e;throw e}};
 const problem=m=>once(`problem|${JSON.stringify([m,parts0(m)])}`,()=>attempt(()=>{guard(m);for(const x of leaves(m)){data(x.dataset);const a=measure(x),c=condition(x);if(a&&['sum','avg'].includes(x.agg)&&typed(a)!=='number')fail('type',`${AGGS[x.agg]} needs a number, but ${field(x.dataset,x.column).label} is ${typed(a)==='string'?'text':'a '+typed(a)}`,{metric:x.name});if(c&&typed(c)!=='boolean')fail('type','A condition must be true or false',{metric:x.name});joins(x.dataset,x.use_relationships||[],[a,c])}evaluate(m,{period:[0,-1]})}));
 function parts0(m){try{return leaves(m)}catch{return 0}}
 const reach=(m,dim)=>once(`reach|${JSON.stringify([m,parts0(m)])}|${dim}`,()=>attempt(()=>leaves(m).forEach(x=>{limits(x.dataset,x.use_relationships);joins(x.dataset,x.use_relationships||[],[dimension(dim,x).node])})));
 const allowed=m=>model.dimensions.filter(d=>(!m.dimensions||m.dimensions.includes(d.name))&&!reach(m,d.name)).map(d=>d.name);
 // Tables, fields and joins read by a metric, for diagrams and impact analysis
 const uses=(m,by=[])=>{const out={tables:new Set,fields:new Set,rels:new Set};attempt(()=>{for(const x of leaves(m)){out.tables.add(x.dataset);const use=x.use_relationships||[],nodes=[];if(x.column)out.fields.add(`${x.dataset}.${x.column}`);attempt(()=>x.filter&&walk(parse(x.filter),c=>c.k==='col'&&out.fields.add(`${c.t||x.dataset}.${c.c}`)));for(const d of by)if(dims[d]?.column&&!dims[d].time_grain)out.fields.add(dims[d].column);attempt(()=>nodes.push(measure(x)));attempt(()=>nodes.push(condition(x)));attempt(()=>nodes.push(timeOf(x.dataset)));for(const d of by)attempt(()=>nodes.push(dimension(d,x).node));for(const n of nodes)n&&walk(n,c=>{if(c.k!=='col')return;out.fields.add(`${c.t}.${c.c}`);attempt(()=>{for(const e of path(x.dataset,c.t,use)){out.tables.add(e.to);out.rels.add(e.r.name);e.fc.forEach(f=>out.fields.add(`${e.from}.${f}`));e.tc.forEach(f=>out.fields.add(`${e.to}.${f}`))}})})}});return out};
 const extent=()=>once('extent',()=>{let lo=Infinity,hi=-Infinity;for(const d of model.datasets)if(d.time_column&&d.role!=='dimension')attempt(()=>{const c=data(d.name).cols[d.time_column];if(c?.type==='date')for(const x of c.v){if(x<lo)lo=x;if(x>hi)hi=x}});return hi>=lo?[lo,hi]:null});
 // Distinct values of a dimension or field, for filters and questions
 const values=(node,limit=500)=>{const s=new Map,home=node.t;const f=compile(node,home);for(let i=0;i<data(home).rows;i++){const v=f(i);if(v!=null){s.set(v,(s.get(v)||0)+1);if(s.size>limit)return null}}return [...s.keys()].sort((a,b)=>a<b?-1:1)};
 // The values of a dimension in the rows this person sees, over all KPIs. null: they see every row
 const visible=n=>{if(!Object.keys(rows).length)return null;const out=new Set,done=new Set;for(const m of model.metrics){const home=m.dataset,use=m.use_relationships||[],k=`${home}|${use}`;if(m.type!=='simple'||done.has(k))continue;done.add(k);attempt(()=>{const f=wording(dimension(n,m),home,use),fs=limits(home,use).map(([x,v])=>[wording(x,home,use),new Set(v)]);for(let i=0;i<data(home).rows;i++)if(fs.every(([w,on])=>on.has(w(i))))out.add(f(i))})}return out};
 const dimValues=n=>once(`values|${n}`,()=>{const d=dims[n];if(!d||d.time_grain)return null;let r=null;attempt(()=>{const x=column(d.column);r=(x.k==='col'?values(x):exprValues(x,d.column.split('.')[0]))?.map(v=>typed(x)==='date'?fromDay(v):String(v))});const seen=r&&visible(n);return seen?r.filter(v=>seen.has(v)):r});
 const exprValues=(x,home)=>{const f=compile(x,home),s=new Set;for(let i=0;i<data(home).rows;i++){const v=f(i);if(v!=null)s.add(v)}return [...s].sort((a,b)=>a<b?-1:1)};
 // Share of rows whose key finds no match on the other side
 const orphans=r=>once(`orphans|${r.name}|${r.from_columns}|${r.to_columns}`,()=>{let n=0,k=0;const c=col(r.from,r.from_columns[0]),l=link({from:r.from,to:r.to,fc:r.from_columns,tc:r.to_columns});for(let i=0;i<l.length;i++)if(c.dict?c.v[i]>=0:c.v[i]===c.v[i]){k++;if(l[i]<0)n++}return {missing:n,rows:k}});
 // Rows after a join that repeats, to show how bad the double counting is
 const fanout=r=>once(`fanout|${r.name}`,()=>{const count=new Map,b=data(r.to),a=data(r.from),bc=col(r.to,r.to_columns[0]),ac=col(r.from,r.from_columns[0]),t=sets[r.from].time_column&&a.cols[sets[r.from].time_column];let last=-Infinity;if(t&&sets[r.from].fact_type==='snapshot')for(const x of t.v)if(x>last)last=x;for(let i=0;i<b.rows;i++){const k=cell(bc,i);if(k!=null)count.set(k,(count.get(k)||0)+1)}let rows=0,after=0;for(let i=0;i<a.rows;i++){if(last>-Infinity&&t.v[i]!==last)continue;rows++;after+=Math.max(1,count.get(cell(ac,i))||0)}return {rows,after,date:last>-Infinity?fromDay(last):null}});
 const fieldValues=(t,c)=>once(`fv|${t}|${c}`,()=>{let r=null;attempt(()=>{const x=column(`${t}.${c}`);r=exprValues(x,t).slice(0,2001);if(typed(x)==='date')r=r.map(fromDay)});return r});
 const evalField=(t,c)=>{const x=column(`${t}.${c}`),f=compile(x,t),date=typed(x)==='date';return i=>{const v=f(i);return v==null?null:date?fromDay(v):v}};
 return {query,value,sql,problem,reach,allowed,uses,extent,dimValues,fieldValues,evalField,orphans,fanout,unique,path,field,tree,typed,parts,leaves,metric,attempt,months,check:(text,home)=>attempt(()=>{const x=tree(text,home);joins(home,[],[x]);compile(x,home)}),typeOf:(text,home)=>typed(tree(text,home))}}
return {open,parse,print,text,split,walk,cell,toDay,fromDay,periodDays,bucket,QueryError,AGGS,BLANK,CLOSED,FEW,id}})();
