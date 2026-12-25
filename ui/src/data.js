/* ---------- tables in memory: reading files, guessing types, storage ---------- */
const bo=s=>String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').replace(/[^a-z0-9% ]/g,' ').replace(/\s+/g,' ').trim();
const snake=s=>bo(s).replace(/[% ]+/g,'_').replace(/^_+|_+$/g,'').replace(/^(\d)/,'n$1');
const unique=(n,used)=>{let x=n,i=2;while(used.has(x))x=`${n}_${i++}`;used.add(x);return x};
const PERSONAL=/(^|_)(full_name|first_name|last_name|surname|email|phone|mobile|birth|birthday|dob|address|salary|passport|gender|ho_ten|ngay_sinh)(_|$)/;

function parseCsv(text){text=text.replace(/^\ufeff/,'');const first=text.split('\n',1)[0],sep=[',',';','\t','|'].sort((a,b)=>first.split(b).length-first.split(a).length)[0],rows=[];let row=[],cell='',quoted=false;
 for(let i=0;i<text.length;i++){const c=text[i];if(quoted){if(c==='"'){if(text[i+1]==='"'){cell+='"';i++}else quoted=false}else cell+=c}else if(c==='"'&&!cell)quoted=true;else if(c===sep){row.push(cell);cell=''}else if(c==='\n'){row.push(cell.replace(/\r$/,''));rows.push(row);row=[];cell=''}else cell+=c}
 if(cell||row.length){row.push(cell.replace(/\r$/,''));rows.push(row)}return rows.filter(r=>r.some(v=>v.trim()!==''))}
// An .xlsx file is a zip of XML parts. Returns every sheet that has a header and at least one row.
async function parseXlsx(buffer){const v=new DataView(buffer),bytes=new Uint8Array(buffer),text=new TextDecoder(),files={};let end=bytes.length-22;while(end>=0&&v.getUint32(end,true)!==0x06054b50)end--;if(end<0)throw Error('not a zip');
 for(let n=v.getUint16(end+10,true),p=v.getUint32(end+16,true);n--;){const name=v.getUint16(p+28,true),at=v.getUint32(p+42,true);files[text.decode(bytes.subarray(p+46,p+46+name))]={method:v.getUint16(p+10,true),size:v.getUint32(p+20,true),at};p+=46+name+v.getUint16(p+30,true)+v.getUint16(p+32,true)}
 const xml=async name=>{const f=files[name];if(!f)return null;const s=f.at+30+v.getUint16(f.at+26,true)+v.getUint16(f.at+28,true),raw=bytes.subarray(s,s+f.size),out=f.method?await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).text():text.decode(raw);return new DOMParser().parseFromString(out,'text/xml')};
 const all=(n,t)=>[...n.getElementsByTagNameNS('*',t)],book=await xml('xl/workbook.xml'),rels=await xml('xl/_rels/workbook.xml.rels');if(!book||!rels)throw Error('no workbook');
 const strings=await xml('xl/sharedStrings.xml'),shared=strings?all(strings,'si').map(s=>all(s,'t').filter(t=>t.parentNode.localName!=='rPh').map(t=>t.textContent).join('')):[];
 const styles=await xml('xl/styles.xml'),custom=new Set(styles?all(styles,'numFmt').filter(f=>/[dy]/i.test(f.getAttribute('formatCode').replace(/"[^"]*"|\[[^\]]*\]/g,''))).map(f=>f.getAttribute('numFmtId')):[]),xfs=styles&&all(styles,'cellXfs')[0],isDate=(xfs?all(xfs,'xf'):[]).map(x=>{const f=x.getAttribute('numFmtId');return f>=14&&f<=17||f==22||custom.has(f)});
 const base=all(book,'workbookPr')[0]?.getAttribute('date1904')==='1'?24107:25569,sheets=[];
 for(const sheet of all(book,'sheet')){const rid=sheet.getAttribute('r:id'),target=all(rels,'Relationship').find(r=>r.getAttribute('Id')===rid)?.getAttribute('Target');if(!target)continue;const data=await xml(target.startsWith('/')?target.slice(1):'xl/'+target);if(!data)continue;
  const rows=all(data,'row').map(r=>{const out=[];for(const c of all(r,'c')){const ref=c.getAttribute('r'),i=ref?[...ref.replace(/\d/g,'')].reduce((n,l)=>n*26+l.charCodeAt()-64,0)-1:out.length,t=c.getAttribute('t'),raw=all(c,'v')[0]?.textContent??'';out[i]=t==='s'?shared[+raw]:t==='inlineStr'?all(c,'t').map(x=>x.textContent).join(''):t==='b'?(raw==='1'?'true':'false'):raw&&isDate[+(c.getAttribute('s')||0)]?new Date(Math.round((+raw-base)*864e5)).toISOString().slice(0,10):raw}return Array.from(out,x=>x??'')}).filter(r=>r.some(x=>x!==''));
  if(rows.length>1)sheets.push({name:sheet.getAttribute('name'),rows})}
 if(!sheets.length)throw Error('empty');return sheets}

/* text to values: numbers may use 1,234.5 or 1.234,5, dates may be ISO or day/month/year */
const NUM_US=/^[-+]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?(e[-+]?\d+)?$/i,NUM_EU=/^[-+]?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$/,CODE=/^[-+]?0\d/,ISO=/^\d{4}-\d\d-\d\d([T ].*)?$/,SLASH=/^(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{4})( .*)?$/;
const strip=x=>x.replace(/^[$€£₫]\s*|\s*[$€£₫]$/g,'');
function guess(list,order){const v=list.filter(x=>x!=='');if(!v.length)return {type:'string'};const every=f=>v.every(f);
 if(every(x=>ISO.test(x)&&Engine.toDay(x)===Engine.toDay(x)))return {type:'date',read:'iso'};
 if(every(x=>SLASH.test(x))){let a=0,b=0;for(const x of v){const m=SLASH.exec(x);a=Math.max(a,+m[1]);b=Math.max(b,+m[2])}if(a<=31&&b<=31&&!(a>12&&b>12)){const read=a>12?'dmy':b>12?'mdy':order||'dmy';return {type:'date',read,unsure:a<=12&&b<=12}}}
 const s=v.map(strip),code=s.some(x=>CODE.test(x)&&!/^[-+]?0[.,]/.test(x));if(!code){const us=s.every(x=>NUM_US.test(x)),eu=s.every(x=>NUM_EU.test(x));if(us||eu){const read=us?'us':'eu',n=s.map(x=>toNumber(x,read));if(n.every(x=>Math.abs(x)<1e15))return {type:n.every(Number.isInteger)?'integer':'decimal',read}}}
 return {type:'string'}}
const toNumber=(x,read)=>+(read==='eu'?x.replace(/\./g,'').replace(',','.'):x.replace(/,/g,''));
const toDate=(x,read)=>{if(ISO.test(x))return Engine.toDay(x);const m=SLASH.exec(x);if(!m)return NaN;const [d,mo]=read==='mdy'?[m[2],m[1]]:[m[1],m[2]];return Engine.toDay(`${m[3]}-${mo.padStart(2,'0')}-${d.padStart(2,'0')}`)};
// Build one column; bad counts the values that do not fit the type
function build(list,type,read){const n=list.length;if(type==='string'){const at=new Map,dict=[],v=new Int32Array(n);for(let i=0;i<n;i++){const x=list[i];if(x===''||x==null){v[i]=-1;continue}let c=at.get(x);if(c===undefined){at.set(x,c=dict.length);dict.push(x)}v[i]=c}return {type,v,dict,bad:0}}
 const v=new Float64Array(n);let bad=0;for(let i=0;i<n;i++){const x=list[i];if(x===''||x==null){v[i]=NaN;continue}let k;if(type==='date')k=toDate(x,read);else{const s=strip(x);k=NUM_US.test(s)&&read!=='eu'||NUM_EU.test(s)?toNumber(s,read==='eu'||!NUM_US.test(s)?'eu':'us'):NaN;if(type==='integer'&&!Number.isInteger(k))k=NaN}if(k!==k)bad++;v[i]=k}return {type,v,bad}}
const asText=(col,n)=>Array.from({length:n},(_,i)=>{const x=Engine.cell(col,i);return x==null?'':String(x)});
// Header and rows to a table plus the description of its fields
function toTable(rows,order){const head=rows[0].map(x=>x.trim()),width=Math.max(...rows.slice(0,200).map(r=>r.length)),names=new Set,columns=[],cols={};
 for(let i=0;i<width;i++){const text=rows.slice(1).map(r=>(r[i]??'').trim());if(!head[i]&&text.every(x=>!x))continue;const label=head[i]||`Column ${i+1}`,name=unique(snake(label)||`column_${i+1}`,names),g=guess(text,order),c=build(text,g.type,g.read);delete c.bad;cols[name]=c;columns.push({name,type:g.type,label,...(PERSONAL.test(name)?{sensitivity:'personal'}:{}),...(g.unsure?{unsure:true}:{})})}
 if(!columns.length)throw Error('empty');return {data:{rows:rows.length-1,cols},columns}}
// Put new rows under the old ones; fields only one side has are left empty on the other
function appendRows(a,b){const cols={};for(const n of new Set([...Object.keys(a.cols),...Object.keys(b.cols)])){const x=a.cols[n],y=b.cols[n],type=x?.type===y?.type||!y?x?.type??y.type:!x?y.type:['integer','decimal'].includes(x.type)&&['integer','decimal'].includes(y.type)?'decimal':'string';cols[n]=build([...(x?asText(x,a.rows):Array(a.rows).fill('')),...(y?asText(y,b.rows):Array(b.rows).fill(''))],type,'us');delete cols[n].bad}return {rows:a.rows+b.rows,cols}}
const profile=(col,n)=>{let full=0;const seen=new Set;for(let i=0;i<n;i++){const x=col.v[i];if(col.dict?x>=0:x===x){full++;seen.add(x)}}return {full,distinct:seen.size,unique:full===n&&n>0&&seen.size===n}};

/* packed tables: the samples inside the page, and exported project files */
const PACK_TYPES={i1:Int8Array,i2:Int16Array,i4:Int32Array,f8:Float64Array},EMPTY={i1:-128,i2:-32768,i4:-2147483648};
const bytesOf=async s=>new Uint8Array(await new Response(new Blob([Uint8Array.from(atob(s),c=>c.charCodeAt())]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
async function unpack(p){const bytes=await bytesOf(p.bin),out={};for(const [name,t] of Object.entries(p.tables)){const cols={};for(const [c,k] of Object.entries(t.cols)){const T=PACK_TYPES[k.w],a=new T(bytes.slice(k.at,k.at+t.rows*T.BYTES_PER_ELEMENT).buffer);if(k.delta)for(let i=1;i<a.length;i++)a[i]+=a[i-1];if(k.dict)cols[c]={type:'string',v:Int32Array.from(a),dict:k.dict};else{const e=EMPTY[k.w],s=k.scale||1;cols[c]={type:k.type,v:Float64Array.from(a,x=>x===e?NaN:x/s)}}}out[name]={rows:t.rows,cols}}return out}
async function pack(tables){let at=0;const parts=[],out={};for(const [name,t] of Object.entries(tables)){const cols={};for(const [c,k] of Object.entries(t.cols)){const w=k.dict?'i4':'f8',b=new Uint8Array(PACK_TYPES[w].from(k.v).buffer);cols[c]={w,at,...(k.dict?{dict:k.dict}:{type:k.type})};at+=b.length;parts.push(b)}out[name]={rows:t.rows,cols}}
 const z=new Uint8Array(await new Response(new Blob(parts).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());let s='';for(let i=0;i<z.length;i+=32768)s+=String.fromCharCode(...z.subarray(i,i+32768));return {bin:btoa(s),tables:out}}

/* the Studio's own server, if it opened this page: it adds a meta tag with its address */
const API=document.querySelector('meta[name=studio-api]')?.content||'';let LIVE=[],SMART=false,MCP=null,USER=null;const can=right=>!API||!!USER?.can.includes(right),viewing=()=>!can('edit'); // people who only view get numbers from the server, never tables
async function call(path,body,method=body?'POST':'GET',more){let r;try{r=await fetch(`${API}/${path}`,{method,headers:{'X-Studio':'1',...more,...(body?{'Content-Type':'application/json'}:{})},body:body&&JSON.stringify(body)})}catch{throw Error('The Studio server does not answer. Check that run.py is still running')}
 if(r.status===401){await signIn();return call(path,body,method,more)}
 if(r.status===204)return null;const x=await r.json().catch(()=>null);if(!r.ok)throw Object.assign(Error(x?.error||`The server answered ${r.status}`),{status:r.status});return x}
// "rev" marks each saved state of a model. The server refuses a save made on top of a state it no longer has, so nobody overwrites someone else
const ServerStore={failed:new Map,revs:{},last:null,get ok(){return !this.failed.size},get why(){return [...this.failed.values()][0]},async open(){const s=await call('session');USER=s.user;if(!USER)await signIn(s.setup);try{const h=await call('health');LIVE=h.connectors;SMART=h.assistant;MCP=h.mcp}catch(e){this.failed.set('start',e)}},keys:s=>call(`store/${s}`),
 async all(s){const l=await call(`store/${s}`);if(s==='models')for(const d of l)this.revs[d.id]=[d.rev||''];return l},
 async get(s,k){try{const x=await call(`store/${s}/${k}`);return s==='tables'?Object.assign((await unpack(x)).table,{closed:x.closed}):x}catch(e){if(e.status===404)return;throw e}},
 put(s,k,v){return this.last=Promise.resolve(this.last).then(()=>this.send(s,k,v))}, // one at a time, so an older state never lands on a newer one
 async send(s,k,v){const was=this.ok;try{if(s==='tables')await call(`store/${s}/${k}`,await pack({table:v}),'PUT');else{const old=this.revs[k]??=[''],rev=v.rev=newId('r'),replaces=old.join();old.push(rev);const r=await call(`store/${s}/${k}`,v,'PUT',{'X-Replaces':replaces});this.revs[k]=[rev];if(r)backToDraft(k,r.draft)}
   this.failed.delete(k);for(const [n,e] of this.failed)if(!e.status)this.failed.delete(n);if(!was)draw(true);return true}catch(e){this.failed.set(k,e);draw(true);return false}},
 async drop(s,k){try{await call(`store/${s}/${k}`,null,'DELETE');this.failed.delete(k);return true}catch(e){if(s==='models')toast(e.message);return false}}};

/* browser storage, used without the server: models as documents, table data as typed arrays */
const BrowserStore={db:null,ok:true,async open(){try{this.db=await new Promise((ok,no)=>{const r=indexedDB.open('semantic-studio',1);r.onupgradeneeded=()=>{r.result.createObjectStore('models');r.result.createObjectStore('tables')};r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error);r.onblocked=()=>no(Error('blocked'))})}catch{this.ok=false}},
 run(store,mode,f){return new Promise((ok,no)=>{if(!this.db)return ok(null);try{const t=this.db.transaction(store,mode),r=f(t.objectStore(store));t.oncomplete=()=>ok(r?.result);t.onerror=t.onabort=()=>no(t.error)}catch(e){no(e)}})},
 get(s,k){return this.run(s,'readonly',o=>o.get(k))},keys(s){return this.run(s,'readonly',o=>o.getAllKeys())},all(s){return this.run(s,'readonly',o=>o.getAll())},
 async put(s,k,v){try{await this.run(s,'readwrite',o=>o.put(v,k));return true}catch{this.ok=false;return false}},async drop(s,k){try{await this.run(s,'readwrite',o=>o.delete(k))}catch{}return true}};
const Store=API?ServerStore:BrowserStore;
