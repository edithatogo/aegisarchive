'use strict';
// Reuse Archive's existing locked Playwright installation and qualified Python.
// External navigation is intercepted and aborted. No screenshots or traces of real data.
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const fs=require('node:fs/promises');
const os=require('node:os');
const path=require('node:path');
const readline=require('node:readline');
const {createRequire}=require('node:module');
const root=path.resolve(__dirname,'..');
const archive=path.join(root,'modules','aegisarchive');
const {chromium}=createRequire(path.join(archive,'package.json'))('playwright');
const configured=process.env.AEGIS_TEST_PYTHON;
const python=configured?(path.isAbsolute(configured)?configured:path.resolve(archive,configured)):(process.platform==='win32'?'python':'python3');
let stage='fixture startup';
// Never print error messages, stacks, URLs, headers or browser page contents.
// The diagnostic is restricted to fixed categories, counts and DOM booleans.
const observed={navigation_status:null,script_status:null,api_requests:0,api_responses:0,api_non_success:0,failed_requests:0,blocked_requests:0,page_errors:0,page_error_categories:{},dom:null};
function failureCategory(error){
    const message=String(error?.message||'');
    for(const code of ['ERR_BLOCKED_BY_ADMINISTRATOR','ERR_BLOCKED_BY_CLIENT','ERR_CONNECTION_REFUSED','ERR_CONNECTION_RESET','ERR_ABORTED','ERR_TIMED_OUT','ERR_EMPTY_RESPONSE','ERR_INVALID_URL']){
        if(message.includes('net::'+code)||message===code)return code;
    }
    if(error?.name==='AssertionError')return 'assertion';
    if(error?.name==='TimeoutError')return 'timeout';
    if(error?.name==='TypeError')return 'type_error';
    if(error?.name==='SyntaxError')return 'syntax_error';
    if(message.includes('unsafe-eval')||message.includes('Content Security Policy'))return 'csp_evaluation';
    if(error?.name==='EvalError')return 'eval_error';
    if(error?.name==='ReferenceError')return 'reference_error';
    if(error?.name==='SecurityError')return 'security_error';
    if(error?.name==='DOMException')return 'dom_exception';
    if(message.includes('Cannot read properties of null'))return 'missing_dom_element';
    return 'other_error';
}

async function main(){
    const folder=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'aegis-console-'));
    const child=spawn(python,['-I','-B',path.join(root,'scripts','browser_acceptance.py'),'--fixture-dir',folder,'--portal-fixture'],
                      {cwd:root,stdio:['ignore','pipe','pipe']});
    child.stderr.resume();
    const closed=new Promise(resolve=>child.once('close',resolve));
    let browser,page;
    try{
        const ready=await new Promise((resolve,reject)=>{
            const lines=readline.createInterface({input:child.stdout});
            const timer=setTimeout(()=>{lines.close();reject(Error('startup timeout'));},60000);
            const finish=(error,line)=>{clearTimeout(timer);lines.close();error?reject(error):resolve(line);};
            child.once('error',()=>finish(Error('fixture startup failed')));
            child.once('exit',()=>finish(Error('fixture exited')));
            lines.once('line',line=>finish(null,line));
        });
        const address=new URL(ready);
        assert.equal(address.protocol,'http:');
        assert.equal(address.hostname,'127.0.0.1');
        assert.equal(address.pathname,'/');
        assert.equal(address.search,'');
        assert.match(address.hash,/^#[A-Za-z0-9_-]{43}$/);
        const origin=address.origin;
        stage='sandboxed browser launch';
        browser=await chromium.launch({headless:true,chromiumSandbox:true,channel:process.env.AEGIS_BROWSER_CHANNEL||undefined});
        const context=await browser.newContext({viewport:{width:1024,height:760},serviceWorkers:'block'});
        let blocked=0,errors=0;
        await context.route('**/*',route=>{
            if(new URL(route.request().url()).origin!==origin){blocked++;observed.blocked_requests++;return route.abort();}
            return route.continue();
        });
        page=await context.newPage();
        page.on('pageerror',error=>{
            errors++;observed.page_errors++;
            const category=failureCategory(error);
            observed.page_error_categories[category]=(observed.page_error_categories[category]||0)+1;
        });
        page.on('request',request=>{
            const url=new URL(request.url());
            if(url.origin===origin&&url.pathname==='/api')observed.api_requests++;
        });
        page.on('requestfailed',()=>{observed.failed_requests++;});
        page.on('response',response=>{
            const url=new URL(response.url());
            if(url.origin!==origin)return;
            if(url.pathname==='/')observed.navigation_status=response.status();
            else if(url.pathname==='/app.js')observed.script_status=response.status();
            else if(url.pathname==='/api'){
                observed.api_responses++;
                if(response.status()<200||response.status()>=300)observed.api_non_success++;
            }
        });
        page.setDefaultTimeout(30000);
        const button=name=>page.getByRole('button',{name,exact:true});
        const heading=name=>page.getByRole('heading',{name,exact:true});
        const result=page.locator('#result');
        const done=()=>page.locator('#result[aria-busy="false"]').waitFor({state:'visible'});
        async function click(name){await button(name).click();await done();}
        stage='overview navigation';
        await page.goto(address.href);
        // Wait for the same DOM state using Playwright locators, not a string
        // expression evaluated in the page under the application's strict CSP.
        stage='overview selected-scope status';
        await page.locator('#status').filter({hasText:'Selected collections: demo'}).waitFor({state:'visible'});
        stage='overview selected-scope search enabled';
        await page.locator('[data-action="search"]:enabled').waitFor({state:'visible'});
        stage='overview fragment removal';
        assert.equal(new URL(page.url()).hash,'');
        stage='grounded context input';
        await page.locator('#query').fill('water');
        stage='grounded context submission';
        await click('Grounded context');
        stage='grounded context result';
        await heading('Water report').waitFor();
        stage='Archive search and keyboard navigation';
        await button('Archive').focus();await page.keyboard.press('Enter');
        assert.equal(await button('Archive').getAttribute('aria-pressed'),'true');
        assert.equal(await page.locator('#search').isVisible(),false);
        await page.locator('#archivequery').fill('archiveneedle');await click('Search Archive');
        await result.getByText('archiveneedle',{exact:true}).waitFor();
        assert.match(await result.innerText(),/revision [a-f0-9]{64}/);
        stage='Knowledge workflow';
        await click('Knowledge');
        await page.locator('#knowledgequery').fill('planning');await click('Search Knowledge');
        await heading('Planning meeting').waitFor();
        await click('Review organisation proposals');
        await page.getByRole('table',{name:'Selected proposals'}).waitFor();
        await page.locator('#calendarstart').fill('2026-01-01T08:00:00Z');
        await page.locator('#calendarend').fill('2026-01-01T11:00:00Z');
        await page.locator('#calendarbuffer').fill('15');await click('Analyse calendar window');
        await page.getByRole('table',{name:'Candidate gaps (UTC)'}).waitFor();
        assert.match(await result.innerText(),/Busy: 3600 seconds/);
        assert.match(await result.innerText(),/candidate gaps: 5400 seconds/);
        assert.match(await result.innerText(),/not confirmed availability/);
        stage='Graph and Motion';
        await click('Graph explorer');await click('Load current graph');
        const graphNode=button('document · Water report');
        await graphNode.waitFor();
        stage='graph keyboard detail focus';
        await graphNode.focus();await page.keyboard.press('Enter');await done();
        const graphDetail=heading('Water report');
        await graphDetail.waitFor();
        await page.getByRole('table',{name:'Evidence-linked relationships'}).waitFor();
        assert.equal(await graphDetail.evaluate(node=>node===document.activeElement),true);
        stage='graph keyboard detail controls';
        await page.keyboard.press('Tab');
        const graphJson=result.locator('summary');
        assert.equal(await graphJson.innerText(),'Inspect response JSON');
        assert.equal(await graphJson.evaluate(node=>node===document.activeElement),true);
        await page.keyboard.press('Enter');
        assert.equal(await result.locator('details').evaluate(node=>node.open),true);
        await page.keyboard.press('Enter');
        assert.equal(await result.locator('details').evaluate(node=>node.open),false);
        await page.keyboard.press('Tab');
        assert.equal(await button('Back to graph results').evaluate(node=>node===document.activeElement),true);
        stage='graph keyboard return focus';
        await page.keyboard.press('Enter');await done();
        assert.equal(await graphNode.evaluate(node=>node===document.activeElement),true);
        stage='graph filter keyboard focus';
        const graphFilter=page.locator('#graphfilter');
        await graphFilter.focus();await page.keyboard.type('water');
        assert.equal(await graphFilter.inputValue(),'water');
        assert.equal(await graphFilter.evaluate(node=>node===document.activeElement),true);
        await graphNode.waitFor();
        stage='Graph and Motion';
        await click('Task recording');
        assert.equal(await button('Record explicit event').isDisabled(),true);
        await click('Load session');await result.getByText('Revision: none',{exact:true}).waitFor();
        await page.locator('#case').fill('case1');await page.locator('#task').fill('task1');
        await page.locator('#label').fill('Review');await click('Record explicit event');
        await heading('Observation recorded').waitFor();
        await click('Analyse selected session');
        await page.getByRole('table',{name:'Observed tasks'}).waitFor();
        assert.match(await result.innerText(),/right_censored/);
        await page.locator('#kind').selectOption('task_complete');
        await click('Record explicit event');await heading('Observation recorded').waitFor();
        await click('Analyse selected session');
        assert.match(await result.innerText(),/complete/);
        stage='Forge review and catalogue';
        await click('Review queue');await click('Refresh review status');
        await page.getByRole('table',{name:'Review steps'}).waitFor();
        assert.match(await result.innerText(),/ready_for_review/);
        assert.equal(await page.getByRole('button',{name:/^(execute|approve)$/i}).count(),0);
        await click('Actions & scope');
        await heading('calendar-window · knowledge').waitFor();
        await heading('motion-summary · motion').waitFor();
        stage='responsive layout and local request boundary';
        await page.setViewportSize({width:375,height:812});
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
        assert.equal(blocked,0);assert.equal(errors,0);
        stage='attended portal navigation remains outside the local API';
        await click('Overview & search');
        const portalLink=page.locator('#portal-link');
        assert.equal(await portalLink.getAttribute('href'),'https://portal.example.test/search?type=guide');
        assert.equal(await portalLink.getAttribute('target'),'_blank');
        assert.equal(await portalLink.getAttribute('rel'),'noopener noreferrer');
        await page.locator('#portal-form').waitFor({state:'visible'});
        await page.locator('#portal-query').fill('water & planning');
        const refusedNavigation=context.waitForEvent('requestfailed',{
            predicate:request=>new URL(request.url()).origin!==origin});
        await button('Search intranet').click();
        const refusedRequest=await refusedNavigation;
        assert.equal(refusedRequest.url(),'https://portal.example.test/search?type=guide&q=water+%26+planning');
        assert.equal(refusedRequest.isNavigationRequest(),true);
        const sentHeaders=await refusedRequest.allHeaders();
        for(const header of ['authorization','cookie','referer'])assert.equal(sentHeaders[header],undefined);
        assert.equal(blocked,1);assert.equal(errors,0);
        console.log(JSON.stringify({status:'passed',platform:process.platform,arch:process.arch,browser:browser.version(),
            sandbox_requested:true,loopback_only:true,synthetic_fixture:true,
            workflows:['overview','archive','knowledge','calendar','graph','motion','forge','catalogue','portal'],
            keyboard_navigation:true,graph_keyboard_navigation:true,external_portal_navigation_blocked:true}));
        await context.close();
    }catch(error){
        if(page&&!page.isClosed()){
            // Count only the expected elements, never emit their text or the token.
            try{
                observed.dom={
                    status_ready:(await page.locator('#status').filter({hasText:'Selected collections: demo'}).count())===1,
                    search_enabled:(await page.locator('[data-action="search"]:enabled').count())===1,
                    result_idle:(await page.locator('#result[aria-busy="false"]').count())===1,
                    fragment_removed:new URL(page.url()).hash===''
                };
            }catch{observed.dom=null;}
        }
        throw error;
    }finally{
        try{if(browser)await browser.close();}
        finally{
            if(child.exitCode===null&&child.signalCode===null)child.kill();
            await closed;
            await fs.rm(folder,{recursive:true,force:true});
        }
    }
}
main().catch(error=>{console.error(JSON.stringify({status:'failed',stage,category:failureCategory(error),...observed}));process.exitCode=1;});
