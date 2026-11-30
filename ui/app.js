'use strict';
const $=id=>document.getElementById(id),token=location.hash.slice(1);
history.replaceState(null,'',location.pathname);
let revision=null,graph=null,workspace=null,catalogue=new Map(),busy=false,view='search';
async function call(action,args={}){
    const r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token},body:JSON.stringify({action,...args}),cache:'no-store'});
    const v=await r.json();if(!r.ok)throw Error(v.detail||v.error);return v;
}
function element(tag,value){const e=document.createElement(tag);e.textContent=String(value??'');return e;}
function clear(){ $('result').replaceChildren();$('message').textContent=''; }
function output(tag,value){$('result').append(element(tag,value));}
function raw(value){const d=document.createElement('details');d.append(element('summary','Inspect response JSON'),element('pre',JSON.stringify(value,null,2)));$('result').append(d);}
function table(label,columns,rows){
    const wrap=document.createElement('div');wrap.className='table-wrap';
    const t=document.createElement('table'),head=document.createElement('thead'),hr=document.createElement('tr'),body=document.createElement('tbody');
    t.append(element('caption',label));
    for(const name of columns){const th=element('th',name);th.scope='col';hr.append(th);}
    head.append(hr);t.append(head);
    for(const row of rows.slice(0,100)){const tr=document.createElement('tr');for(const cell of row)tr.append(element('td',cell));body.append(tr);}
    t.append(body);wrap.append(t);$('result').append(wrap);
    if(!rows.length)output('p','No rows in the selected scope.');
    if(rows.length>100)output('p','Showing 100 of '+rows.length+' rows; inspect JSON or use the CLI for the full response.');
}
function controls(){
    for(const b of document.querySelectorAll('[data-action]')){
        const entry=catalogue.get(b.dataset.action);
        b.disabled=busy||!entry?.scope_selected||(b.dataset.action==='record'&&revision===null);
    }
    for(const b of document.querySelectorAll('nav button'))b.disabled=busy;
    $('collection').disabled=busy||!workspace?.collections.length;
    $('refreshstatus').disabled=busy;$('loadactions').disabled=busy;
    $('result').setAttribute('aria-busy',String(busy));
}
async function perform(fn,success='Complete.'){
    if(busy)return;busy=true;clear();$('message').textContent='Working…';controls();
    try{await fn();$('message').textContent=success;}
    catch(e){$('result').replaceChildren();$('message').textContent='Request refused: '+e.message;}
    finally{busy=false;controls();}
}
function scopeCard(name,count,detail){
    const c=document.createElement('article');c.className='card';c.append(element('h3',name),element('p',count),element('small',detail));return c;
}
function showCatalogue(){
    const list=$('actionlist');list.replaceChildren();
    for(const action of catalogue.values()){
        const a=document.createElement('article');
        a.append(element('h3',action.name+' · '+action.module),
                 element('p',(action.effect==='manual_observation'?'Manual observation; revision required':'Read only')+' · '+(action.scope==='none'?'No selection required':action.scope+(action.scope_selected?' selected':' not selected'))),
                 element('small','Required fields: '+(action.fields.join(', ')||'none')));
        list.append(a);
    }
}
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

async function refreshWorkspace(){
    workspace=null;catalogue=new Map();revision=null;graph=null;controls();
    $('scope-cards').replaceChildren();$('actionlist').replaceChildren();$('collection').replaceChildren();
    $('status').textContent='Checking selected workspace…';
    const s=await call('status'),a=await call('actions');
    workspace=s;catalogue=new Map(a.actions.map(entry=>[entry.name,entry]));
    $('scope-cards').append(scopeCard('Archive',s.archive_catalogues+' catalogues','Selected preserved sources'),
        scopeCard('Knowledge',s.collections.length+' collections',s.collections.join(', ')||'No collection selected'),
        scopeCard('Motion',s.session||'No session selected','Manual observation only'),
        scopeCard('Forge',s.queue_files+' review files','Execution disabled'));
    for(const name of s.collections){const option=element('option',name);option.value=name;$('collection').append(option);}
    $('status').textContent='Selected collections: '+(s.collections.join(', ')||'none')+' · archive catalogues: '+s.archive_catalogues+' · session: '+(s.session||'not selected')+' · execution disabled';
    configurePortalSearch(s.portal_search);
    showCatalogue();
}
function evidence(v){
    const groups=v.evidence?[{scope:'Grounded Knowledge context',hits:v.evidence}]:v.scopes;
    let total=0;
    for(const group of groups){
        output('h3',group.scope);total+=group.hits.length;
        for(const r of group.hits){
            const a=document.createElement('article'),uri=r.uri||r.original?.url||'',rev=r.revision||r.revision_id||r.original?.revision_id;
            a.append(element('h3',r.title||uri||r.id||'Evidence'),element('p',r.quote||r.excerpt||''),
                element('small',uri+' · revision '+(rev||'see source record')));
            $('result').append(a);
        }
    }
    if(!total)output('p','No matching evidence in selected scope.');
    if(v.ranking)output('p',v.ranking);
    raw(v);
}
function renderGraph(focusId=null){
    if(!graph||busy&&view!=='graph')return;
    $('result').replaceChildren();
    const q=$('graphfilter').value.toLowerCase();
    const matches=graph.nodes.filter(n=>(n.type+' '+n.title).toLowerCase().includes(q));
    output('p',graph.nodes.length+' nodes · '+graph.links.length+' links · '+graph.unresolved_source_edges+' unresolved source edges');
    for(const node of matches.slice(0,100)){
        const b=element('button',node.type+' · '+node.title),a=document.createElement('article');
        b.type='button';b.onclick=()=>{
            $('result').replaceChildren();
            const title=element('h3',node.title);title.tabIndex=-1;$('result').append(title);
            output('p',node.uri+' · revision '+node.revision);
            const relationships=graph.links.filter(e=>[e.source,e.target,e.evidence].includes(node.id));
            table('Evidence-linked relationships',['Relation','Source','Target','Evidence'],relationships.map(e=>[e.relation,e.source,e.target,e.evidence]));
            raw({node,relationships});
            const back=element('button','Back to graph results');back.onclick=()=>renderGraph(node.id);$('result').append(back);
            title.focus();
        };
        a.append(b,element('small',node.scope+' · revision '+node.revision));$('result').append(a);
        if(node.id===focusId)b.focus();
    }
    output('p','Showing '+Math.min(matches.length,100)+' of '+matches.length+' matching nodes.');
}
function proposals(v){
    output('h3','Organisation proposals · '+v.collection);
    output('p','Review only. Applied: '+v.report.applied+(v.report.truncated?' · Results truncated':''));
    table('Selected proposals',['Kind','Suggestion','Evidence IDs'],v.report.proposals.map(p=>[p.kind,p.suggestion,p.evidence.join(', ')]));raw(v);
}
function calendar(v){
    const r=v.report;output('h3','Observed calendar · '+v.collection);
    output('p','Busy: '+r.busy_seconds+' seconds · candidate gaps: '+r.free_candidate_seconds+' seconds · buffer: '+r.buffer_minutes+' minutes');
    output('p','Candidate gaps are not confirmed availability. Unknown events: '+r.unknown_event_ids.length+'.');
    table('Candidate gaps (UTC)',['Start','End'],r.free_candidates);
    if(r.busy_intervals)table('Observed busy intervals (UTC)',['Start','End'],r.busy_intervals);
    if(r.blocked_intervals)table('Buffered blocked intervals (UTC)',['Start','End'],r.blocked_intervals);
    if(r.unknown_events)table('Unresolved events',['Reason','Source','Revision'],r.unknown_events.map(x=>[x.reason,x.uri,x.revision]));
    else if(r.unknown_event_ids.length)table('Unresolved events',['Record ID'],r.unknown_event_ids.map(x=>[x]));
    table('Source evidence',['Source','Revision'],r.evidence.map(x=>[x.uri,x.revision]));raw(v);
}
function session(v){
    revision=v.revision;output('h3','Session · '+v.session);
    output('p','Revision: '+v.revision);
    const events=v.document?.events||[];
    table('Recorded observations',['When','Kind','Case','Task','Label'],events.map(e=>[e.at,e.kind,e.case,e.task,e.label]));raw(v);
}
function motionSummary(v){
    output('h3','Motion analysis · '+v.session);output('p','Revision: '+v.revision);
    if(!v.report){output('p','No observations recorded.');return;}
    const r=v.report;output('p',r.scope);
    table('Observed tasks',['Case','Task','Status','Elapsed s','Active s','Waiting s','Unknown s'],r.tasks.map(t=>[t.case,t.task,t.status||'complete',t.elapsed_seconds,t.active_seconds,t.waiting_seconds,t.unknown_seconds]));
    table('Observed variants',['Activities','Cases'],r.variants.map(x=>[x.activities.join(' → '),x.cases]));raw(v);
}
function reviewQueue(v){
    output('h3','Selected Forge review queue');output('p','No command execution or approval is available in this console.');
    for(const plan of v){
        output('h3','Plan or workflow '+plan.id);output('p','File SHA-256: '+plan.file_sha256);
        table('Review steps',['Plan ID','Executable','Status','Inputs'],plan.steps.map(s=>[s.plan_id,s.executable,s.status,s.input_count]));
    }
    if(!v.length)output('p','No review files selected.');raw(v);
}
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>{
    if(busy)return;view=b.dataset.view;graph=null;clear();
    for(const c of document.querySelectorAll('nav button')){c.setAttribute('aria-pressed',String(c===b));$(c.dataset.view).hidden=c!==b;}
};
function searchForm(form,input,action){$(form).onsubmit=e=>{e.preventDefault();perform(async()=>evidence(await call(action,{query:$(input).value})));};}
searchForm('searchform','query','search');searchForm('archiveform','archivequery','archive-search');searchForm('knowledgeform','knowledgequery','knowledge-search');
$('grounded').onclick=()=>{if($('query').reportValidity())perform(async()=>evidence(await call('grounded',{query:$('query').value})));};
$('proposals').onclick=()=>perform(async()=>proposals(await call('proposals',{collection:$('collection').value})));
$('calendarform').onsubmit=e=>{e.preventDefault();perform(async()=>calendar(await call('calendar-window',{collection:$('collection').value,start:$('calendarstart').value,end:$('calendarend').value,buffer_minutes:Number($('calendarbuffer').value)})));};
$('loadgraph').onclick=()=>perform(async()=>{graph=null;graph=await call('graph');renderGraph();});
$('graphfilter').oninput=()=>{if(!busy)renderGraph();};
$('session').onclick=()=>perform(async()=>{revision=null;session(await call('session'));});
$('motionsummary').onclick=()=>perform(async()=>motionSummary(await call('motion-summary')));
$('record').onsubmit=e=>{e.preventDefault();perform(async()=>{
    if(revision===null)throw Error('Load the selected session first.');
    const args={expected:revision};revision=null;
    for(const k of ['kind','actor','case','task','label'])args[k]=$(k).value;
    const r=await call('record',args);revision=r.revision;output('h3','Observation recorded');output('p','Revision: '+r.revision);raw(r);
},'Observation recorded.');};
$('loadqueue').onclick=()=>perform(async()=>reviewQueue(await call('queue')));
$('refreshstatus').onclick=$('loadactions').onclick=()=>perform(refreshWorkspace,'Workspace refreshed.');
perform(refreshWorkspace,'Workspace ready.');
