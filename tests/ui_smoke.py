"""Optional UI test. Requires Playwright and Microsoft Edge. Uses a simulated API."""
from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as w:
 b=w.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport=dict(width=960,height=760))
 errors=[]
 page.on('pageerror', lambda e: errors.append(e))
 page.set_default_timeout(4000)
 page.goto((Path(__file__).resolve().parents[1]/'cleaner/ui/index.html').resolve().as_uri())
 page.evaluate(r"""async () => {
 const folder = {action:'checked_delete',title:'Old & <exports>',path:'C:\\Downloads\\Old & <exports>',detail:'Check what is inside.',count:348, size:350*1024**2,last_used:Date.now()/1000-110*86400,group:'old'};
 const overview = {drive:{path:'C:\\',label:'Windows',total:512e9,free:150e9,used:362e9},admin:false,
 suggestions:[folder,{...folder,group:'dependencies',title:'node_modules',path:'C:\\Sites\\node_modules',size:45*1024**2,last_used:Date.now()/1000-400*86400},
 {action:'clear',id:'test',risk:'review',group:'cache',title:'Temporary files',size:43*1024**2, detail:'Temporary files from installers'}],
 apps:[],other_apps:0,caches:[{id:'test',name:'Temp',desc:'Fixture',size:43*1024**2}]};
 window.pywebview={api:{overview:async()=>overview,icons:async()=>({}),list_folder:async path=>({path,rows:[],size:0})}};
 Object.assign(window.pywebview.api, {
 check:async()=>[],job_status:async()=>({}),execute:async items=>{
 window.payload=items;overview.suggestions.shift();
 return {files:348,counted:items[0].size,freed:0,drive:overview.drive,skipped:[],skipped_count:0,leftovers:[]}
 },prescan:()=>{}, drives:async()=>[overview.drive],
 drive_states:async()=>({[overview.drive.path]:{state:"done"}}),
 start_scan:async()=>{},scan_status:async()=>({state:"done"}),
 overview:()=>new Promise(resolve=>setTimeout(()=>resolve(overview),500))
 });
 await loadDrives();
 }""")
 page.get_by_role("button",name="Open",exact=True).click()
 page.wait_for_selector("#v-scan:not(.hidden)")
 page.wait_for_selector("#v-drive:not(.hidden)")
 assert not errors,errors
 assert page.locator('[data-inspect],[data-bin],[data-filter]').count()==0
 assert page.locator('input:checked').count()==0
 assert page.locator('#tab-rec [data-reveal]').count()==2
 box=page.locator('[data-g="folders"] input[data-key]')
 box.check()
 assert '350' in page.locator('#selSize').inner_text()
 page.locator('input[data-group=dependencies]').check()
 assert '395' in page.locator('#selSize').inner_text()
 page.click('#selGo')
 page.wait_for_selector('#dYes')
 assert 'permanently' in page.locator('#dlg').inner_text()
 assert '395' in page.locator('#dYes').inner_text()
 page.click('#dNo')
 page.click('#selClear')
 assert page.locator('input:checked').count()==0
 assert not errors, errors
 print('Open, select, size, confirm, cancel and clear passed')

 for tab in ['apps','cache','explore','rec']:
  page.click('[data-tab='+tab+']')
  page.wait_for_selector('#tab-'+tab+':visible')
  if tab=='cache':
   page.click('#clearAll')
   page.click('#dNo')
 box.check()
 page.click('#selGo')
 page.click('#dYes')
 page.get_by_text('Space freed').wait_for()
 payload=page.evaluate('window.payload')
 assert len(payload)==1 and payload[0]['action']=='checked_delete' and payload[0]['size']==350*1024**2
 page.wait_for_function("document.querySelector('#selSize').innerText.includes('0 B')")
 assert not errors,errors
 print('Tabs, cache cancel, single deletion payload, result and selection reset passed')
 b.close()
