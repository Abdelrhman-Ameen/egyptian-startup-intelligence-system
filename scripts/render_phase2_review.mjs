import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
import path from 'node:path';
import fs from 'node:fs/promises';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const require=createRequire(process.env.EDA_NODE_MODULES?path.join(process.env.EDA_NODE_MODULES,'package.json'):import.meta.url);
const {chromium}=require('playwright');
const output=path.join(root,'tmp/phase2_review_preview');await fs.mkdir(output,{recursive:true});
const browser=await chromium.launch({channel:'msedge',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1080},deviceScaleFactor:1});
 await page.goto(pathToFileURL(path.join(root,'reports/phase2_review/simulation_readiness_deep_dive_ar.html')).href);
 await page.screenshot({path:path.join(output,'overview.png')});
 for(const id of ['decisions','poland','questions','models','architecture']){
  await page.locator(`#${id}`).scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(output,`${id}.png`)});
 }
 await page.locator('.architecture').screenshot({path:path.join(output,'architecture_detail.png')});
 const checks=await page.evaluate(()=>({width:document.documentElement.clientWidth,contentWidth:document.documentElement.scrollWidth,
   images:document.images.length,brokenImages:[...document.images].filter(i=>!i.complete||i.naturalWidth===0).length,
   sections:document.querySelectorAll('section').length,direction:getComputedStyle(document.body).direction,
   questionRows:document.querySelector('#questions table')?.rows.length,architectureCount:document.querySelectorAll('.architecture svg').length}));
 await fs.writeFile(path.join(output,'layout_checks.json'),JSON.stringify(checks,null,2));console.log(JSON.stringify(checks));
}finally{await browser.close();}
