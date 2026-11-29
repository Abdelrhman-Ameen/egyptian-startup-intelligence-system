import {createRequire} from 'node:module';
import {fileURLToPath,pathToFileURL} from 'node:url';
import path from 'node:path';
import fs from 'node:fs/promises';

// Presentation-only conversion. The source report and numerical results stay intact.
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const require=createRequire(process.env.EDA_NODE_MODULES?path.join(process.env.EDA_NODE_MODULES,'package.json'):import.meta.url);
const {chromium}=require('playwright');
const source=path.join(root,'reports/phase2_review/simulation_readiness_deep_dive_ar.html');
const target=path.join(root,'output/pdf/simulation_readiness_deep_dive_ar.pdf');
const qa=path.join(root,'tmp/pdfs/phase2');
await fs.mkdir(path.dirname(target),{recursive:true});
await fs.mkdir(qa,{recursive:true});
const browser=await chromium.launch({channel:'msedge',headless:true});
try {
 const page=await browser.newPage({viewport:{width:1100,height:780}});
 await page.goto(pathToFileURL(source).href,{waitUntil:'networkidle'});
 const audit=await page.evaluate(()=>{
  const originalTables=[...document.querySelectorAll('table')];
  const originalCells=originalTables.flatMap(t=>[...t.querySelectorAll('th,td')].map(c=>c.textContent.trim()));
  const originalParagraphs=[...document.querySelectorAll('main p')].map(p=>p.textContent.trim());
  for(const d of document.querySelectorAll('details')){
   d.open=true;
   // Keep the CSV link with its table title, never on an otherwise empty page.
   const linkParagraph=d.querySelector(':scope > p');
   if(linkParagraph){d.querySelector('summary').append(' · ',...linkParagraph.childNodes);linkParagraph.remove();}
  }
  for(const a of document.querySelectorAll('a[href]'))a.setAttribute('href',a.href);
  // The fifteen-column accounting example reads better with one metric per row.
  for(const table of originalTables){
   const headers=[...table.querySelectorAll('thead th')].map(c=>c.textContent);
   if(headers.length!==15)continue;
   const rows=[...table.querySelectorAll('tbody tr')].map(r=>[...r.cells].map(c=>c.textContent));
   const next=document.createElement('table');next.className='transposed';
   const head=next.createTHead().insertRow();
   for(const value of [headers[0],...rows.map(r=>r[0])]){const c=document.createElement('th');c.textContent=value;head.append(c);}
   const body=next.createTBody();
   for(let i=1;i<headers.length;i++){const row=body.insertRow();for(const value of [headers[i],...rows.map(r=>r[i])])row.insertCell().textContent=value;}
   table.replaceWith(next);
  }
  // Split very wide numeric tables; repeat the identifying column in each part.
  for(const table of [...document.querySelectorAll('.numeric table')]){
   const headers=[...table.querySelectorAll('thead th')];
   if(headers.length<=7)continue;
   const rows=[...table.querySelectorAll('tbody tr')];
   const keyCount=['stratum','target'].includes(headers[1]?.textContent.trim())?2:1;
   const keyIndices=Array.from({length:keyCount},(_,i)=>i);
   for(let start=keyCount;start<headers.length;start+=5){
    const indices=[...keyIndices,...Array.from({length:Math.min(5,headers.length-start)},(_,i)=>start+i)];
    const next=document.createElement('table');next.className='split-numeric';
    if(keyCount===2)next.classList.add('two-keys');
    if(headers[1]?.textContent.trim()==='target')next.classList.add('feature-target');
    const head=next.createTHead().insertRow();indices.forEach(i=>head.append(headers[i].cloneNode(true)));
    const body=next.createTBody();for(const row of rows){const r=body.insertRow();indices.forEach(i=>r.append(row.cells[i].cloneNode(true)));}
    table.before(next);
   }
   table.remove();
  }
  // A question's eight columns become a readable two-column record, with all fields.
  const questions=document.querySelector('#questions table');
  const qHeaders=[...questions.querySelectorAll('th')].map(c=>c.textContent);
  const cards=document.createElement('div');cards.className='question-cards';
  for(const row of questions.querySelectorAll('tbody tr')){
   const values=[...row.cells].map(c=>c.textContent);
   const card=document.createElement('div');card.className='question-card';
   const title=document.createElement('h3');title.textContent=values[0]+' · '+values[1];card.append(title);
   const t=document.createElement('table');const body=t.createTBody();
   for(let i=2;i<qHeaders.length;i++){const r=body.insertRow();const label=document.createElement('th');label.textContent=qHeaders[i];r.append(label);r.insertCell().textContent=values[i];}
   card.append(t);cards.append(card);
  }
  questions.replaceWith(cards);
  const after=document.querySelector('main').textContent;
  const missingCells=originalCells.filter(t=>!after.includes(t));
  const missingParagraphs=originalParagraphs.filter(t=>!after.includes(t));
  const images=[...document.images];
  return {sourceTables:originalTables.length,originalCells:originalCells.length,missingCells,missingParagraphs,
   questions:document.querySelectorAll('.question-card').length,sections:document.querySelectorAll('section').length,
   expandedDetails:document.querySelectorAll('details[open]').length,images:images.length,
   brokenImages:images.filter(i=>!i.complete||!i.naturalWidth).length,architecture:document.querySelectorAll('.architecture svg').length};
 });
 // Question ID/label headers remain in the cards' titles rather than a table header.
 audit.missingCells=audit.missingCells.filter(x=>x!=='ID'&&x!=='السؤال');
 if(audit.missingCells.length||audit.missingParagraphs.length||audit.brokenImages||audit.questions!==9)throw new Error(JSON.stringify(audit));
 await page.addStyleTag({content:`
 @page {size:A4 landscape;margin:14mm 15mm 16mm;}
 @media print {
  * {box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact;}
  body {font-family:Tahoma,Arial,sans-serif;font-size:11pt;line-height:1.65;color:#202020;}
  main {padding:0;max-width:none;margin:0;}
  h1 {font-size:22pt;line-height:1.4;margin:0 0 12pt;}
  h2 {font-size:16pt;line-height:1.5;margin:0 0 12pt;padding:0 0 7pt;break-after:avoid;}
  h3 {font-size:12pt;margin:10pt 0 6pt;line-height:1.5;break-after:avoid;}
  p {font-size:10.5pt;line-height:1.7;margin:7pt 0;orphans:3;widows:3;}
  small {font-size:9pt;}
  section {break-before:page;}
  #review {break-before:auto;margin-top:20pt;}
  #sources {break-before:auto;margin-top:20pt;}
  nav {display:none;}
  a,summary {color:#a12626!important;}
  details {display:block;margin:12pt 0;break-inside:auto;}
  summary {display:block;font-size:11pt;line-height:1.5;break-after:avoid;}
  summary::marker,summary::-webkit-details-marker {display:none;}
  div.table {overflow:visible;margin-top:7pt;}
  table {width:100%;min-width:0;table-layout:fixed;font-size:9pt;line-height:1.45;margin:7pt 0 10pt;border-collapse:collapse;}
  th,td {min-width:0;max-width:none;padding:4pt 6pt;vertical-align:top;overflow-wrap:anywhere;word-break:normal;}
  th {background:#f1f1f1;}
  thead {display:table-header-group;}
  tr {break-inside:avoid;}
  .numeric td,.numeric th {white-space:normal;text-align:left;font-size:9pt;}
  .numeric td:first-child,.numeric th:first-child {width:26%;}
  .numeric .two-keys td:nth-child(2),.numeric .two-keys th:nth-child(2) {width:21%;}
  .numeric .feature-target td:first-child,.numeric .feature-target th:first-child {width:24%;}
  .numeric .feature-target td:nth-child(2),.numeric .feature-target th:nth-child(2) {width:6%;}
  #taiwan .numeric th,#taiwan .numeric td {padding-top:3pt;padding-bottom:3pt;}
  #decisions th:first-child {width:15%;}
  #decisions th:nth-child(2) {width:14%;}
  #models th:first-child {width:5%;}
  #models th:nth-child(2) {width:17%;}
  #models th:nth-child(3) {width:10%;}
  .question-card {break-inside:avoid;margin-bottom:15pt;}
  .question-card th {width:15%;}
  .question-card table {font-size:10pt;margin-top:5pt;line-height:1.6;}
  figure {break-inside:avoid;margin:14pt 0 18pt;text-align:center;}
  figure img {max-width:100%;width:auto;max-height:128mm;object-fit:contain;}
  figcaption {font-size:9pt;line-height:1.6;margin-top:6pt;text-align:right;}
  .architecture {break-inside:avoid;text-align:center;margin:12pt 0;}
  .architecture svg {max-width:100%;width:100%;height:166mm;}
  .note {padding:8pt 11pt;}
 }
 `});
 await page.emulateMedia({media:'print'});
 await page.evaluate(()=>document.fonts.ready);
 await page.pdf({path:target,preferCSSPageSize:true,printBackground:true,displayHeaderFooter:true,outline:true,tagged:true,
  headerTemplate:'<div></div>',footerTemplate:'<div style="font-family:Arial,sans-serif;font-size:8px;width:100%;padding:0 15mm;display:flex;justify-content:space-between;color:#777"><span>Egyptian Startup Intelligence System</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>'});
 await fs.writeFile(path.join(qa,'conversion_audit.json'),JSON.stringify({source,target,...audit},null,2));
 console.log(JSON.stringify({pdf:target,...audit}));
} finally {await browser.close();}
