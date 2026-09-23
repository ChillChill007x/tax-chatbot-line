// Optional browser smoke test: npm install playwright, then node scripts/check_form_ui.cjs
const { chromium } = require('playwright');
const fs = require('node:fs');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  const page = await browser.newPage({viewport:{width:1280,height:1000}});
  const errors = []; page.on('pageerror', e => errors.push(e.message));
  const base = process.env.FORM_TEST_URL || 'http://127.0.0.1:8011';
  fs.mkdirSync('reports', {recursive:true});
  try {
    await Promise.all([page.waitForResponse(r => r.url().endsWith('/api/form-config')), page.goto(base + '/calculator')]);
    await page.getByRole('button',{name:'ลองกรอกตัวอย่างให้ดู'}).click();
    await page.getByRole('button',{name:'โสดกับสมรสต่างกันอย่างไร',exact:true}).click();
    await page.locator('#topic-answer').filter({hasText:'จดทะเบียน'}).waitFor();
    await page.locator('#question').fill('อันนี้ใช้ทำอะไร');
    await page.locator('#ask-button').click();
    await page.locator('.chat-entry.assistant').filter({hasText:'จดทะเบียน'}).waitFor();
    await page.locator('#help-close').click();
    assert.equal(await page.locator('#income').inputValue(),'480000');
    await page.locator('#calculate-button').click();
    await page.locator('#total-tax').filter({hasText:'8,600'}).waitFor();
    await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:'reports/form-desktop.png',fullPage:true,animations:'disabled'});
    await page.locator('#income').fill('500000');
    assert.equal(await page.locator('#result').isVisible(),false);
    await page.locator('#calculate-button').click();
    await page.locator('#total-tax').filter({hasText:'10,600'}).waitFor();
    await page.setViewportSize({width:390,height:844});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    await page.locator('#marital_status').selectOption('married');
    await page.locator('#spouse_eligible').check();
    await page.locator('#calculate-button').click();
    await page.locator('#total-tax').filter({hasText:'6,050'}).waitFor();
    await page.screenshot({path:'reports/form-mobile.png',fullPage:true,animations:'disabled'});
    await page.getByRole('button',{name:'โสดกับสมรสต่างกันอย่างไร',exact:true}).click();
    await page.screenshot({path:'reports/form-mobile-help.png',animations:'disabled'});
    await page.locator('#question').fill('ประกันสุขภาพพ่อแม่ลดหย่อนได้เท่าไหร่');
    await page.locator('#ask-button').click();
    await page.locator('.chat-entry.assistant').filter({hasText:'15,000'}).waitFor();
    await page.locator('#question').fill('ประกันลดหย่อนได้เท่าไหร่');
    await page.locator('#ask-button').click();
    await page.locator('[data-suggest="ประกันสุขภาพตนเอง"]').click();
    await page.locator('.chat-entry.assistant').filter({hasText:'25,000'}).waitFor();
    await page.locator('#help-close').click();
    await page.getByRole('button',{name:'ล้างข้อมูล',exact:true}).click();
    assert.equal(await page.locator('#income').inputValue(),'');
    assert.equal(await page.locator('#result').isVisible(),false);
    // A failed response should preserve the draft and permit retry.
    await page.locator('#income').fill('480000');
    await page.route('**/api/calculate', route=>route.fulfill({status:503,body:'Unavailable'}));
    await page.locator('#calculate-button').click();
    await page.locator('#form-error').filter({hasText:'ลองอีกครั้ง'}).waitFor();
    assert.equal(await page.locator('#income').inputValue(),'480000');
    assert.equal(await page.locator('#calculate-button').isEnabled(),true);
    assert.deepEqual(errors,[]);
    console.log('UI PASS: sample, contextual help, draft preservation, results, stale results, mobile layout, reset, network error.');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
