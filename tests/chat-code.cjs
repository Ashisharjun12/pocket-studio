// Browser regression test. Requires playwright-core, Edge and a running Pocket Studio.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");

const python = [
  "def is_palindrome(word):",
  "    # Compare the two ends",
  "    if len(word) <= 1:",
  "        return True",
  "",
  "    for i in range(len(word)):",
  "        left = word[i]",
  "        right = word[len(word)-i-1]",
  "        if left != right:",
  "            return False",
  "    return True",
  "",
  'print(is_palindrome("racecar"))  # Output: True',
  'print(is_palindrome("hello"))    # Output: False',
].join("\n");
const sql = "SELECT name, COUNT(*) AS total\nFROM orders\nWHERE price > 25\nGROUP BY name;";
const fence = "```";
const html = '<img src=x onerror="window.bad=true">';
const escaped = "\\`\\`\\`";
const reply = [
  "Here’s how you could implement this function:", "", fence+"python", python, fence,
  "Call `is_palindrome` to check a word.", escaped+"SQL", sql, escaped,
  "~~~html", html, "~~~", fence+"rust", 'fn main() { println!("Hello"); }', fence,
  fence+"custom", "\tanswer = 42", fence, fence, "def add(x, y):\n    return x + y",
].join("\r\n");

async function check(page) {
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", {value:{writeText:async text=>{window.copied=text;}}});
  });
  let count = 0;
  await page.route("**/v1/chat/completions", async route => {
    const content = [reply, sql, python][count++];
    await route.fulfill({json:{choices:[{message:{content}}]}});
  });
  await page.goto(process.env.STUDIO_URL || "http://127.0.0.1:8000/");
  const blocks = page.locator(".code-block");
  async function send(total) {
    await page.fill("#prompt","Write code");
    await page.press("#prompt","Enter");
    await blocks.nth(total-1).waitFor({timeout:5000});
    assert.equal(await blocks.count(),total);
  }
  await send(6);
  for (const [i,source] of [python,sql,html,'fn main() { println!("Hello"); }',"\tanswer = 42","def add(x, y):\n    return x + y"].entries()) {
    const block = blocks.nth(i);
    assert.equal(await block.locator("code").textContent(),source);
    if (i !== 4) assert(await block.locator("code span[class^='cm-']").count() > 0);
    const button = block.locator("button");
    await button.click();
    assert.equal(await page.evaluate(()=>window.copied),source);
    assert.equal(await button.textContent(),"Copied!");
  }
  for (const [i,name] of ["Python","SQL"].entries()) {
    const block = blocks.nth(i);
    assert.equal(await block.locator("figcaption span").textContent(),name);
    const colors = await block.locator("code span").evaluateAll(nodes => nodes.map(n=>getComputedStyle(n).color));
    assert(new Set(colors).size >= 3);
  }
  assert.equal(await page.locator(".reply img,.reply script").count(),0);
  assert.equal(await page.evaluate(()=>window.bad),undefined);
  assert.equal(await page.locator(".reply div > code").textContent(),"is_palindrome");
  await page.click("#image");
  await page.click("#chat");
  await page.setViewportSize({width:360,height:780});
  await send(7);
  await send(8);
  assert.equal(await blocks.nth(6).locator("figcaption span").textContent(),"SQL");
  assert.equal(await blocks.nth(7).locator("figcaption span").textContent(),"Python");
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);
}

(async () => {
  const browser = await chromium.launch({channel:"msedge",headless:true});
  try {
    await check(await browser.newPage());
    console.log("Chat code rendering and copying passed");
  } finally {
    await browser.close();
  }
})().catch(error=>{ console.error(error); process.exitCode=1; });
