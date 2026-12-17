const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createRequire } = require('node:module');
const frontend = path.resolve('..', 'frontend');
const local = createRequire(path.join(frontend, 'node_modules', '.vsl-qa', 'package.json'));
const { chromium } = local('playwright');
const [origin, flow] = process.argv.slice(2);
assert.match(origin, /^http:\/\/localhost:\d+$/);

async function dictionary(page) {
  await page.goto(origin + '/tu-dien-ky-hieu');
  const search = page.getByRole('textbox', { name: 'Tìm ký hiệu' });
  const heading = name => page.getByRole('heading', { name, exact: true });
  await heading('Xin chào').waitFor();
  await heading('Xin lỗi').waitFor();
  assert.equal(await heading('Chưa duyệt').count(), 0);
  await search.fill('lỗi');
  await search.press('Enter');
  await heading('Xin chào').waitFor({ state: 'detached' });
  await heading('Xin lỗi').waitFor();
  await search.fill('không có từ này');
  await search.press('Enter');
  await heading('Không tìm thấy ký hiệu').waitFor();
  await page.getByRole('button', { name: /Xóa tìm kiếm/ }).click();
  await heading('Xin chào').waitFor();
  assert.equal(await search.inputValue(), '');
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
    'Horizontal page overflow');
}

async function learner(page) {
  await page.goto(origin + '/lo-trinh-hoc-tap');
  await page.getByRole('link', { name: /Công khai/ }).click();
  await page.getByRole('link', { name: /Đăng nhập để lưu tiến độ/ }).click();
  await page.getByLabel('Email', { exact: true }).fill('learner@example.com');
  await page.locator('input[type=password]').fill(fs.readFileSync(0, 'utf8'));
  await page.locator('form button[type=submit]').click();
  await page.getByRole('button', { name: 'Đánh dấu hoàn thành' }).click();
  const done = page.getByText('Đã hoàn thành', { exact: true });
  await done.waitFor();
  await page.reload();
  await done.waitFor();
  await page.getByRole('link', { name: /Tất cả khóa học/ }).click();
  await page.getByText('1/1 bài học đã hoàn thành', { exact: true }).waitFor();
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const viewport = flow.endsWith('mobile') ? { width: 375, height: 812 } : { width: 1366, height: 768 };
    const page = await browser.newPage({ viewport, reducedMotion: 'reduce', serviceWorkers: 'block' });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on('pageerror', err => errors.push(err.name));
    await page.route('**/*', route => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort());
    await (flow === 'learner' ? learner : dictionary)(page);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error.message.split('\n').slice(0, 5).join('\n')); process.exitCode = 1; });
