const PW = process.env.ALINA_PW_MODULE || 'C:/1/Instagram/agent/node_modules/playwright';
const { chromium } = require(PW);
const fs = require('fs');
const CDP = 'http://127.0.0.1:9224';
const urls = [
  ['obeliskamm','https://x.com/obeliskAMM/status/2138054163984507073'],
  ['orderx','https://x.com/TradingProtocol/status/2138561319473123787/photo/1'],
  ['andy_luigino','https://x.com/Andy_Luigino/status/2138546745369936358'],
  ['saplingdotllc','https://x.com/saplingdotllc/status/2138666971675730092'],
  ['rattleclient','https://x.com/Markcjj3/status/2138394934155555263'],
  ['fredjumpagent','https://x.com/FredJumpAgent/status/2125996982657220820'],
  ['heddleonchain','https://x.com/0xNitaRose/status/2137158731700002941'],
  ['capyquant','https://x.com/CapyQuant_/status/2138112645035163950']
];
(async () => {
  const browser = await chromium.connectOverCDP(CDP);
  const out = [];
  try {
    const ctx = browser.contexts()[0];
    const page = await ctx.newPage();
    page.setDefaultTimeout(15000);
    for (const [key, url] of urls) {
      const rec = {key, url, ok:false};
      try {
        await page.goto(url, {waitUntil:'domcontentloaded', timeout:45000});
        await page.waitForTimeout(6500);
        rec.title = await page.title().catch(()=> '');
        rec.data = await page.evaluate(() => {
          const clean = s => (s || '').replace(/\s+\n/g,'\n').trim();
          const articles = [...document.querySelectorAll('article')].slice(0,5).map((a, idx) => ({
            idx,
            text: clean(a.innerText),
            tweetTexts: [...a.querySelectorAll('[data-testid="tweetText"]')].map(e => clean(e.innerText)),
            time: a.querySelector('time')?.getAttribute('datetime') || '',
            links: [...a.querySelectorAll('a[href]')].map(a => ({text: clean(a.innerText), href: a.href})).filter(x => x.href).slice(0,30)
          }));
          return {
            url: location.href,
            bodyStart: clean(document.body?.innerText || '').slice(0, 2000),
            articles
          };
        });
        rec.ok = true;
      } catch (e) {
        rec.error = String(e).slice(0, 500);
      }
      out.push(rec);
    }
    await page.close().catch(()=>{});
  } finally {
    await browser.close().catch(()=>{});
  }
  fs.writeFileSync('padscan_xprobe.json', JSON.stringify(out, null, 2), 'utf8');
  console.log('written', out.map(r => `${r.key}:${r.ok?'ok':'err'}`).join(' '));
})().catch(e => { console.error('ERR', String(e).slice(0, 500)); process.exit(1); });
