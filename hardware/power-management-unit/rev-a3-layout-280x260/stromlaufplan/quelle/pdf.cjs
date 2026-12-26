// Fügt SVG-Seiten zu einer PDF zusammen (A3 quer). Aufruf: node pdf.cjs out.pdf seite1.svg seite2.svg ...
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const [, , out, ...svgs] = process.argv;
  const body = svgs.map(f => `<div class="p">${fs.readFileSync(f, 'utf8')}</div>`).join('\n');
  const html = `<html><head><meta charset="utf-8"><style>@page{size:420mm 297mm;margin:0}body{margin:0}
  .p{width:420mm;height:297mm;page-break-after:always;overflow:hidden}.p:last-child{page-break-after:auto}</style></head><body>${body}</body></html>`;
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.setContent(html, { waitUntil: 'load' });
  await page.pdf({ path: out, width: '420mm', height: '297mm', printBackground: true });
  await browser.close();
})();
