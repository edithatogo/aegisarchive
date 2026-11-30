'use strict';
// Reuse Archive's existing locked Playwright installation and qualified Python.
// No external requests, screenshots or traces of real data.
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

async function main(){
    const folder=await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()),'aegis-console-'));
    const child=spawn(python,['-I','-B',path.join(root,'scripts','browser_acceptance.py'),'--fixture-dir',folder],
                      {cwd:root,stdio:['ignore','pipe','pipe']});
    child.stderr.resume();
    const closed=new Promise(resolve=>child.once('close',resolve));
    let browser;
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
            if(new URL(route.request().url()).origin!==origin){blocked++;return route.abort();}
            return route.continue();
        });
        const page=await context.newPage();
        page.on('pageerror',()=>{errors++;});
        page.setDefaultTimeout(30000);
        const button=name=>page.getByRole('button',{name,exact:true});
        const heading=name=>page.getByRole('heading',{name,exact:true});
        const result=page.locator('#result');
        const done=()=>page.waitForFunction("document.querySelector('#result').getAttribute('aria-busy')==='false'");
        async function click(name){await button(name).click();await done();}
        stage='overview and scope';
        await page.goto(address.href);
        await page.waitForFunction("document.querySelector('#status').textContent.includes('Selected collections: demo') && !document.querySelector('[data-action=search]').disabled");
        assert.equal(new URL(page.url()).hash,'');
        await page.locator('#query').fill('water');await click('Grounded context');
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
        await button('document · Water report').waitFor();
        await click('document · Water report');
        await page.getByRole('table',{name:'Evidence-linked relationships'}).waitFor();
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
        console.log(JSON.stringify({status:'passed',platform:process.platform,arch:process.arch,browser:browser.version(),
            sandbox_requested:true,loopback_only:true,synthetic_fixture:true,
            workflows:['overview','archive','knowledge','calendar','graph','motion','forge','catalogue'],keyboard_navigation:true}));
        await context.close();
    }finally{
        try{if(browser)await browser.close();}
        finally{
            if(child.exitCode===null&&child.signalCode===null)child.kill();
            await closed;
            await fs.rm(folder,{recursive:true,force:true});
        }
    }
}
main().catch(()=>{console.error('Workbench browser acceptance failed at '+stage);process.exitCode=1;});
