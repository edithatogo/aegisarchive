/* Shared offline coverage report, graph and crawl-rule preview. Licensed under Apache-2.0. */
(function(root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./crawl_rules.js'));
  else root.ArchiveReports = factory(root.CrawlRules);
}(typeof self !== 'undefined' ? self : this, function(CrawlRules) {
 'use strict';
 const receiptByteLimit=16*1024*1024;
 const states=['captured','excluded','failed','pending','unsupported'];
 const esc=v=>String(v==null?'':v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const object=x=>x!==null && typeof x==='object' && !Array.isArray(x);
 const integer=x=>Number.isSafeInteger(x) && x>=0;
 const hash=x=>typeof x==='string' && /^[a-f0-9]{64}$/.test(x);
 function validUrl(value) {
   if(typeof value!=='string' || Array.from(value).length>8192 || /[\x00-\x20\x7f]/.test(value))throw Error('Invalid URL');
   const u=new URL(value);if(!['http:','https:'].includes(u.protocol) || u.username || u.password)throw Error('Invalid URL');return u;
 }
 function canonical(value,depth=0,state={nodes:0,minimumBytes:0}) {
   if(depth>20 || ++state.nodes>1000000 || ++state.minimumBytes>receiptByteLimit)throw Error('Receipt structural limit');
   if(typeof value==='string') {
     for(let i=0;i<value.length;i++){
       const c=value.charCodeAt(i);
       if(c>=0xd800 && c<=0xdbff){const next=value.charCodeAt(++i);if(!(next>=0xdc00 && next<=0xdfff))throw Error('Invalid Unicode string');}
       else if(c>=0xdc00 && c<=0xdfff)throw Error('Invalid Unicode string');
     }
     state.minimumBytes+=new TextEncoder().encode(value).length;
     if(state.minimumBytes>receiptByteLimit)throw Error('Receipt byte limit');
     return JSON.stringify(value);
   }
   if(value===null || typeof value==='boolean')return JSON.stringify(value);
   if(typeof value==='number' && (Number.isSafeInteger(value) || (state.allowFractional && Number.isFinite(value) && Math.abs(value)<=Number.MAX_SAFE_INTEGER)))return JSON.stringify(value);
   if(Array.isArray(value)){if(value.length>1000000)throw Error('Receipt structural limit');return '['+value.map(x=>canonical(x,depth+1,state)).join(',')+']';}
   if(object(value)){const keys=Object.keys(value);if(keys.length>1000000)throw Error('Receipt structural limit');return '{'+keys.sort().map(k=>canonical(k,depth+1,state)+':'+canonical(value[k],depth+1,state)).join(',')+'}';}
   throw Error('Receipt requires JSON values and safe integers');
 }
 const total=values=>{const n=values.reduce((a,b)=>a+b,0);if(!integer(n))throw Error('Unsafe total');return n;};
 function strictParse(text) {
   // Scan structure before parsing: reject excessive depth and duplicate keys,
   // including escaped aliases, without treating braces inside strings as nodes.
   const stack=[];
   for(let i=0;i<text.length;i++) {
     const c=text[i];
     if(c==='{' || c==='['){stack.push(c==='{'?new Set():null);if(stack.length>21)throw Error('Receipt nesting limit');}
     else if(c==='}' || c===']')stack.pop();
     else if(c==='"') {
       const start=i++;
       while(i<text.length && text[i]!=='"'){if(text[i]==='\\')i++;i++;}
       let next=i+1;while(/\s/.test(text[next] || '') && next<text.length)next++;
       if(text[next]===':' && stack.at(-1) instanceof Set) {
         const key=JSON.parse(text.slice(start,i+1)),keys=stack.at(-1);
         if(keys.has(key))throw Error('Duplicate JSON key');keys.add(key);
       }
     }
   }
   return JSON.parse(text);
 }
 async function buildReport(receipt,expectedIdentity=null,receiptText=null) {
   const state=()=>({nodes:0,minimumBytes:0,allowFractional:receiptText!==null});
   const snapshot=canonical(receipt,0,state());
   if(receiptText!==null && (typeof receiptText!=='string' || new TextEncoder().encode(receiptText).length>receiptByteLimit))throw Error('Receipt byte limit');
   if(receiptText!==null && (typeof receiptText!=='string' || canonical(strictParse(receiptText),0,state())!==snapshot))throw Error('Source JSON does not match receipt');
   const encoded=new TextEncoder().encode(receiptText===null ? snapshot : receiptText);
   receipt=JSON.parse(snapshot);
   if(encoded.length>receiptByteLimit)throw Error('Receipt byte limit');
   if(!object(receipt) || receipt.schema_version!==1 || !Array.isArray(receipt.resources) || receipt.resources.length>10000 || !object(receipt.counts))throw Error('Invalid receipt');
   const resources=receipt.resources,counts=Object.fromEntries(states.map(x=>[x,0])),seen=new Set();
   for(const r of resources) {
     if(!object(r))throw Error('Invalid resource');validUrl(r.url);
     if(seen.has(r.url) || !states.includes(r.state))throw Error('Duplicate URL or unknown state');seen.add(r.url);counts[r.state]++;
     if(r.parentUrl!=null)validUrl(r.parentUrl);if(r.redirect_to!=null)validUrl(r.redirect_to);
     for(const field of ['bytes','declared_bytes'])if(r[field]!=null && !integer(r[field]))throw Error('Invalid bytes');
     if(r.status!=null && (!integer(r.status) || r.status>599))throw Error('Invalid status');
     if(r.state==='captured' && (!integer(r.bytes) || !hash(r.sha256) || !integer(r.status) || r.status<200 || r.status>=400))throw Error('Invalid captured resource');
   }
   if(!integer(receipt.discovered) || receipt.discovered!==resources.length || Object.keys(receipt.counts).length!==states.length || states.some(x=>receipt.counts[x]!==counts[x]))throw Error('Receipt totals do not reconcile');
   if(typeof receipt.complete!=='boolean' || !Array.isArray(receipt.limitations) || (receipt.complete && (!resources.length || counts.captured!==resources.length || receipt.limitations.length)))throw Error('Invalid completeness assertion');
   if(!object(receipt.archives))throw Error('Missing archive identities');
   for(const key of ['warc','cdx']){const a=receipt.archives[key];if(!object(a) || !hash(a.sha256) || (a.bytes!=null && !integer(a.bytes)))throw Error('Invalid archive identity');}
   if(receipt.scope_hosts!=null)CrawlRules.scopeHosts(receipt.scope_hosts);
   if(receipt.link_edges!=null && (!Array.isArray(receipt.link_edges) || receipt.link_edges.length>10000))throw Error('Graph limit');
   for(const e of receipt.link_edges || []){if(!object(e))throw Error('Invalid edge');validUrl(e.source);validUrl(e.target);if(!seen.has(e.source) || !seen.has(e.target))throw Error('Unknown edge endpoint');}
   const identity=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',encoded)),x=>x.toString(16).padStart(2,'0')).join('');
   if(expectedIdentity!==null && (!hash(expectedIdentity) || expectedIdentity!==identity))throw Error('Capture receipt identity mismatch');
   const ordered=[...resources].sort((a,b)=>a.url<b.url?-1:a.url>b.url?1:0);
   const captured=ordered.filter(x=>x.state==='captured'),groups=new Map();
   for(const r of captured){if(!groups.has(r.sha256))groups.set(r.sha256,[]);groups.get(r.sha256).push(r.url);}
   const duplicates=[...groups].filter(([,urls])=>urls.length>1).sort(([a],[b])=>a.localeCompare(b)).map(([sha256,urls])=>({sha256,urls:urls.sort()}));
   const known=resources.filter(x=>integer(x.declared_bytes));
   return {schema_version:1,capture_receipt_sha256:identity,receipt_identity_format:receiptText===null?'canonical_json_utf8':'source_json_utf8',evidence_state:'receipt_assertions_not_archive_verification',receipt,counts,
     totals:{discovered:resources.length,...counts},failures:ordered.filter(x=>x.state==='failed'),missing_resources:ordered.filter(x=>['failed','pending','unsupported'].includes(x.state)),
     redirects:captured.filter(x=>x.status>=300 && x.status<400),duplicates,
     storage:{captured_payload_bytes:total(captured.map(x=>x.bytes)),archive_bytes:['warc','cdx'].every(x=>integer(receipt.archives[x].bytes))?total(['warc','cdx'].map(x=>receipt.archives[x].bytes)):null,
       declared_payload_bytes:total(known.map(x=>x.declared_bytes)),unknown_estimate_resources:resources.length-known.length}};
 }
 function preview(config,resources,hosts) {
   if(!Array.isArray(resources) || resources.length>10000)throw Error('Candidate limit');
   if(new TextEncoder().encode(canonical(resources)).length>receiptByteLimit)throw Error('Preview byte limit');
   hosts=CrawlRules.scopeHosts(hosts);config=CrawlRules.validateRules(config);
   return resources.map(resource=>{const u=validUrl(resource.url);return {resource,decision:CrawlRules.evaluateRules(config,resource,hosts.some(h=>u.hostname===h || u.hostname.endsWith('.'+h)))};});
 }
 function graphData(report,filter='all') {
   if(!object(report) || !hash(report.capture_receipt_sha256) ||
      !['canonical_json_utf8','source_json_utf8'].includes(report.receipt_identity_format) ||
      !object(report.receipt) || !Array.isArray(report.receipt.resources) || report.receipt.resources.length>10000 ||
      !['all','internal','external'].includes(filter))throw Error('Invalid graph report or filter');
   const receipt=report.receipt,known=new Set();
   for(const resource of receipt.resources){if(!object(resource))throw Error('Invalid graph resource');validUrl(resource.url);known.add(resource.url);}
   const hosts=receipt.scope_hosts==null?null:CrawlRules.scopeHosts(receipt.scope_hosts);
   if(filter!=='all' && (!hosts || !hosts.length))throw Error('Recorded scope hosts required for classification');
   const input=Object.hasOwn(receipt,'link_edges')?receipt.link_edges:
     receipt.resources.filter(r=>r.parentUrl!=null).map(r=>({source:r.parentUrl,target:r.url}));
   if(!Array.isArray(input) || input.length>10000)throw Error('Graph edge limit');
   const unique=new Map();
   for(const edge of input) {
     if(!object(edge))throw Error('Invalid graph edge');
     validUrl(edge.source);const target=validUrl(edge.target);
     if(!known.has(edge.source) || !known.has(edge.target))throw Error('Unknown edge endpoint');
     const internal=hosts && hosts.some(h=>target.hostname===h || target.hostname.endsWith('.'+h));
     if(filter==='internal' && !internal || filter==='external' && internal)continue;
     unique.set(JSON.stringify([edge.source,edge.target]),{source:edge.source,target:edge.target});
   }
   const cmp=(a,b)=>a<b?-1:a>b?1:0;
   const edges=[...unique.values()].sort((a,b)=>cmp(a.source,b.source)||cmp(a.target,b.target));
   return {schema_version:1,capture_receipt_sha256:report.capture_receipt_sha256,
     receipt_identity_format:report.receipt_identity_format,filter,scope_hosts:hosts,
     evidence_state:'receipt_assertions_not_archive_verification',edges,
     selected_edge_count:edges.length,displayed_edge_count:Math.min(500,edges.length),clipped_edge_count:Math.max(0,edges.length-500)};
 }
 const xml=value=>esc(Array.from(String(value)).map(c=>{
   const n=c.codePointAt(0);return n===9 || n===10 || n===13 || n>=32 && n<=0xd7ff || n>=0xe000 && n<=0xfffd || n>=0x10000 && n<=0x10ffff?c:'\ufffd';
 }).join(''));
 function graphSvg(graph) {
   if(!object(graph) || graph.schema_version!==1 || !hash(graph.capture_receipt_sha256) ||
      !['canonical_json_utf8','source_json_utf8'].includes(graph.receipt_identity_format) ||
      !['all','internal','external'].includes(graph.filter) || !Array.isArray(graph.edges) || graph.edges.length>10000)throw Error('Invalid graph');
   for(const edge of graph.edges){if(!object(edge))throw Error('Invalid edge');validUrl(edge.source);validUrl(edge.target);}
   const edges=graph.edges.slice(0,500),clipped=graph.edges.length-edges.length;
   const caption=`${edges.length} of ${graph.edges.length} edges; ${clipped} clipped`;
   const desc=`Capture receipt SHA-256 (${graph.receipt_identity_format}): ${graph.capture_receipt_sha256}; filter: ${graph.filter}; ${caption}. Labels shortened to 60 characters; full URLs remain in node titles and JSON. Receipt assertions, not archive verification.`;
   const label=value=>{const chars=Array.from(value);return xml(chars.length>60?chars.slice(0,59).join('')+'…':value);};
   const rows=edges.map((edge,i)=>{const y=80+i*90;return `<g><g><title>${xml(edge.source)}</title><rect x="10" y="${y}" width="540" height="60" fill="#f5f5f5" stroke="#667"/><text x="20" y="${y+35}" font-size="12">${label(edge.source)}</text></g><line x1="550" y1="${y+30}" x2="650" y2="${y+30}" stroke="#667"/><g><title>${xml(edge.target)}</title><rect x="650" y="${y}" width="540" height="60" fill="#f5f5f5" stroke="#667"/><text x="660" y="${y+35}" font-size="12">${label(edge.target)}</text></g></g>`;}).join('');
   return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="${Math.max(160,100+edges.length*90)}" viewBox="0 0 1200 ${Math.max(160,100+edges.length*90)}"><title>Capture link graph</title><desc>${xml(desc)}</desc><text x="10" y="30">${xml(caption)}</text><text x="10" y="55">${xml('Filter: '+graph.filter)}</text>${rows}</svg>`;
 }
 return {escape:esc,buildReport,preview,canonical,graphData,graphSvg,strictParse,receiptByteLimit};
}));
