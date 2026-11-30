'use strict';
const $=id=>document.getElementById(id),token=location.hash.slice(1);history.replaceState(null,'',location.pathname);let revision=null,graph=null;
async function call(action,args={}){const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify({action,...args}),cache:'no-store'});const v=await r.json();if(!r.ok)throw Error(v.detail||v.error);return v;}
function clear(){ $('result').replaceChildren();$('message').textContent=''; }
function show(v){clear();const pre=document.createElement('pre');pre.textContent=JSON.stringify(v,null,2);$('result').append(pre);}
function evidence(v){clear();const rows=v.evidence||v.scopes.flatMap(s=>s.hits||[]);for(const r of rows){const a=document.createElement('article'),h=document.createElement('h3'),p=document.createElement('p'),cite=document.createElement('small');h.textContent=r.title||r.uri||r.id;p.textContent=r.quote||r.excerpt||'';cite.textContent=(r.uri||'')+' · revision '+(r.revision||'see source record');a.append(h,p,cite);$('result').append(a);}if(!rows.length)$('message').textContent='No matching evidence in selected scope.';if(v.evidence){const pre=document.createElement('pre');pre.textContent=JSON.stringify({reviewed_links:v.reviewed_links,identity_candidates:v.identity_candidates,relationship_candidates:v.relationship_candidates},null,2);$('result').append(pre);}}
async function perform(fn){$('message').textContent='Working…';try{await fn();}catch(e){$('message').textContent=e.message;}}
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>{for(const c of document.querySelectorAll('nav button')){c.setAttribute('aria-pressed',String(c===b));$(c.dataset.view).hidden=c!==b;}clear();};
$('searchform').onsubmit=e=>{e.preventDefault();perform(async()=>evidence(await call('search',{query:$('query').value})));};$('grounded').onclick=()=>perform(async()=>evidence(await call('grounded',{query:$('query').value})));
function renderGraph(){if(!graph)return;clear();const q=$('graphfilter').value.toLowerCase();for(const node of graph.nodes.filter(n=>(n.type+' '+n.title).toLowerCase().includes(q)).slice(0,100)){const b=document.createElement('button');b.textContent=node.type+' · '+node.title;b.onclick=()=>show({node,relationships:graph.links.filter(e=>[e.source,e.target,e.evidence].includes(node.id))});const a=document.createElement('article');a.append(b);$('result').append(a);}$('message').textContent='Showing up to 100 matching nodes; click a node to inspect links.';}
$('loadgraph').onclick=()=>perform(async()=>{graph=await call('graph');renderGraph();});$('graphfilter').oninput=renderGraph;
$('session').onclick=()=>perform(async()=>{const s=await call('session');revision=s.revision;show(s);});$('record').onsubmit=e=>{e.preventDefault();perform(async()=>{if(revision===null)throw Error('Load the selected session first.');const args={expected:revision};for(const k of ['kind','actor','case','task','label'])args[k]=$(k).value;const r=await call('record',args);revision=r.revision;show(r);});};$('loadqueue').onclick=()=>perform(async()=>show(await call('queue')));

async function loadActions(){
    $('actionlist').replaceChildren();
    const catalogue=await call('actions');
    for(const action of catalogue.actions){
        const article=document.createElement('article'),heading=document.createElement('h3'),detail=document.createElement('p'),fields=document.createElement('small');
        heading.textContent=action.name+' · '+action.module;
        detail.textContent=(action.effect==='manual_observation'?'Manual observation (requires current revision)':'Read only')+' · '+(action.scope==='none'?'No selection required':action.scope+(action.scope_selected?' selected':' not selected'));
        fields.textContent='Required fields: '+(action.fields.join(', ')||'none');
        article.append(heading,detail,fields);$('actionlist').append(article);
    }
    $('message').textContent='Action catalogue loaded. Execution disabled.';
}
$('loadactions').onclick=()=>perform(loadActions);

function configurePortalSearch(portal) {
  if (!portal) return;
  const destination = new URL(portal.url);
  $('portal-link').href = destination.href;
  $('portal-host').textContent = destination.host;
  $('portal-search').hidden = false;
  if (portal.query_param === null) return;

  const form = $('portal-form');
  form.hidden = false;
  form.onsubmit = event => {
    event.preventDefault();
    const query = $('portal-query').value.trim();
    const search = new URL(destination);
    search.searchParams.set(portal.query_param, query);
    window.open(search.href, '_blank', 'noopener,noreferrer');
  };
}

perform(async()=>{
  const status=await call('status');
  $('status').textContent='Selected collections: '+(status.collections.join(', ')||'none')+' · archive catalogues: '+status.archive_catalogues+' · session: '+(status.session||'not selected')+' · execution disabled';
  configurePortalSearch(status.portal_search);
  $('message').textContent='';
});
