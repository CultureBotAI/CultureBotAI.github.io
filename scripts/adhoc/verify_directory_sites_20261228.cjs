// X-Mech directory audit, 2026-12-28. Run with one project name or --plan.
// Input: GitHub Pages deployment metadata and the live website. Output: private
// Chrome observations under .temp for the 28 website judgements in the hub PR.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const routes = {
  EdgeMech: ['', 'tree.html'],
  GapMech: ['', 'records/', 'records/tree.html', 'corpus/', 'downloads/', 'elements/', 'guide/', 'claims-and-gaps/'],
  ScaleupMech: ['', 'tree.html'],
  RNATraitsMech: ['', 'records/', 'records/records/gnra_tetraloop.html', 'guide/', 'downloads/', 'corpus/', 'elements/']
};
const name = process.argv[2];
if (name === '--plan') {console.log(routes); process.exit(0);}
assert(Object.hasOwn(routes,name));
const base = 'https://culturebotai.github.io/' + name + '/';
function gh(path) {
  return JSON.parse(execFileSync('gh',['api','repos/CultureBotAI/' + name + '/' + path],{encoding:'utf8'}));
}
function deployed() {
  const [deployment] = gh('deployments?environment=github-pages&per_page=1');
  const [status] = gh('deployments/' + deployment.id + '/statuses?per_page=1');
  assert.equal(status.state,'success');
  return {sha:deployment.sha, created:deployment.created_at, published:status.created_at,id:deployment.id,state:status.state};
}
async function capture() {
  const data = {project:name, ...deployed(), started:new Date().toISOString(), pages:[], checks:{}};
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(15000);
    const traffic = new Set();
    page.on('request',r => {if (['fetch','xhr'].includes(r.resourceType())) traffic.add(r.url());});
    for (const path of routes[name]) {
      await page.setViewportSize({width:1280,height:850});
      const response = await page.goto(base + path, {waitUntil:'domcontentloaded',timeout:45000});
      assert(response.ok(),path + ' ' + response.status());
      assert(page.url().startsWith(base));
      if (name === 'EdgeMech' && !path) await page.waitForSelector('#results tbody tr');
      if (name === 'GapMech' && !path) await page.waitForSelector('.gap-open');
      await page.waitForTimeout(650);
      const row = await page.evaluate(() => ({
        url: location.href, title:document.title, text:document.body.innerText.slice(0,12500),
        controls: [...document.querySelectorAll('input, select, button')].slice(0,20).map(e=>e.outerHTML.slice(0,285)),
        links: [...new Set([...document.links].map(e=> e.href))].slice(0,65)
      }));
      assert(row.text.length>30);
      row.modified = response.headers()['last-modified'];
      assert(response.headers()['x-github-request-id']);
      assert(Date.parse(row.modified) >= Date.parse(data.created), path + ' is stale');
      await page.setViewportSize({width:390,height:850});
      await page.waitForTimeout(300);
      row.width = await page.evaluate(()=>document.documentElement.scrollWidth);
      data.pages.push(row);
      console.log(path || '/',row.title,row.width);
    }
    data.requests = [...traffic];
    await interact(page, data.checks);
    data.after = deployed();
    assert.deepEqual(data.after,{sha:data.sha,created:data.created,published:data.published,id:data.id,state:data.state});
    data.finished = new Date().toISOString();
    fs.mkdirSync('.temp/site-observations',{recursive:true});
    fs.writeFileSync('.temp/site-observations/'+name+'.json', JSON.stringify(data,null,2)+'\n');
  } finally {await browser.close();}
}
async function interact(page,checks) {
  await page.setViewportSize({width:1280,height:850});
  if (name === 'GapMech') await require('./gap_directory_20261229.cjs')(page, base, checks);
  if (name === 'EdgeMech') {
    await page.goto(base);
    const first = page.locator('#results tbody tr').first();
    await first.waitFor();
    checks.license = await page.locator('footer').innerText();
    checks.downloads = await page.locator('#downloads a').evaluateAll(nodes=>nodes.map(a=>a.href));
    checks.first = (await first.innerHTML()).slice(0,1700);
    const link = first.locator('a').first();
    const href = await link.getAttribute('href');
    for (const query of [new URL(href).searchParams.get('id'), await link.innerText()]) {
      await page.locator('#query').fill(query);
      await page.waitForTimeout(600);
      checks[query] = await page.locator('#result-count').innerText();
    }
    await page.locator('button[type=reset]').click();
    await page.waitForTimeout(500);
    await page.locator('#next').click();
    checks.next = await page.locator('#page-label').innerText();
    await page.goto(href);
    await page.locator('#detail').waitFor();
    checks.detail = await page.locator('#detail').innerText();
    checks.links = await page.locator('#detail a').evaluateAll(nodes=>nodes.map(a=>a.href));
    await page.goto(base+'tree.html');
    await page.locator('.mt-chart-link').first().press('Enter');
    const row = page.locator('.mt-record').first();
    const id = (await row.locator('.mt-id').innerText()).trim();
    await row.press('Enter');
    const target = await page.getByRole('link',{name:'Open full record',exact:true}).evaluate(a=>a.href);
    await page.goto(target);
    await page.locator('#detail').waitFor();
    assert((await page.locator('#detail').innerText()).includes(id));
    checks.tree = {id,target};
    await page.goto(base+'?content-change=missing#browse');
    await first.waitFor();
    checks.absent = await page.locator('#result-count').innerText();
    await page.goto(base+'?content-review=present#browse');
    await first.waitFor();
    checks.assessed = await page.locator('#result-count').innerText();
    await page.goto(base+'?content-review=unassessed#browse');
    await first.waitFor();
    checks.unassessed = await page.locator('#result-count').innerText();
    await page.route('**/sample.json*',route=>route.abort());
    await page.reload();
    await page.locator('#load-error').waitFor();
    checks.loadError = await page.locator('#load-error').innerText();
  }
  if (name === 'RNATraitsMech') {
    await page.goto(base+'records/');
    const id = (await page.locator('[data-name="GNRA tetraloop"]').getAttribute('data-search')).split(' ')[0];
    for (const query of ['GNRA tetraloop',id]) {
      await page.locator('#filter').fill(query);
      await page.waitForTimeout(350);
      checks[query] = await page.locator('#matches').innerText();
    }
    await page.locator('button[type=reset]').click();
    await page.locator('#content summary').click();
    const filter = page.locator('[data-content-filter="papers"]');
    for (const state of ['present','missing']) {
      await filter.selectOption({index:state==='present'?1:2});
      checks[state] = [page.url(),await page.locator('#matches').innerText(),
        await page.locator('[data-content]:visible').evaluateAll(nodes=>nodes.map(n=>n.dataset.content))];
    }
    await page.reload();
    checks.restored = await filter.inputValue();
    await page.locator('button[type=reset]').click();
    checks.options = await page.locator('#order').innerText();
    await page.locator('#order').selectOption({index:1});
    checks.sorted = await page.locator('article:visible h2').allTextContents();
  }
}
capture().catch(error=>{console.error(error);process.exitCode=1;});
