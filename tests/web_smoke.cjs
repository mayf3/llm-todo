// Optional browser regression, launched by test_web_export.py with a disposable server.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { chromium } = require("playwright");

async function run() {
  const origin = "http://127.0.0.1:" + Number(process.argv[2]);
  const token = readFileSync(0, "utf8");
  const browser = await chromium.launch({ channel: process.env.LLM_TODO_BROWSER_CHANNEL });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    const errors = [];
    let stateReads = 0;
    page.on("pageerror", error => errors.push(error.name));
    page.on("dialog", dialog => dialog.dismiss());
    await page.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin || ["/api/sync", "/api/chat", "/api/chat/stream"].includes(url.pathname)) {
        errors.push("unexpected request");
        return route.abort();
      }
      if (url.pathname === "/api/state") stateReads++;
      return route.continue();
    });

    const visit = path => page.goto(origin + path);
    await visit("/");
    await page.waitForSelector(".fatal");
    assert.equal(stateReads, 1);
    await visit("/skill-tree.html");
    await page.waitForSelector("#st-tree:has-text('加载失败')");
    await page.evaluate(value => localStorage.setItem("llm_todo_token", value), token);

    const denyState = () => page.route(origin + "/api/state", route =>
      route.fulfill({ status: 403, json: { error: "Denied" } }), { times: 1 });
    await denyState();
    await visit("/");
    await page.waitForSelector(".fatal:has-text('Denied')");
    await denyState();
    await visit("/map");
    await page.waitForSelector("#skill-tree:has-text('Denied')");
    await page.route(origin + "/api/skill-tree", route => route.fulfill({ json: {} }), { times: 1 });
    await visit("/skill-tree");
    await page.waitForSelector("#st-tree:has-text('暂无技能数据')");

    await visit("/index.html");
    await page.waitForSelector("#task-list .empty");
    await page.waitForSelector("#chat-messages .empty", { state: "attached" });
    await page.fill("#quick-task-title", "Sample task");
    await page.press("#quick-task-title", "Enter");
    await page.waitForSelector("#task-list:has-text('Sample task')");
    await page.click("[data-action=waiting]");
    await page.selectOption("#status-filter", "waiting");
    await page.click("[data-action=active]");
    await page.selectOption("#status-filter", "active");
    await page.waitForSelector("[data-action=done]");
    for (const view of ["week", "gantt", "history", "draft"]) {
      await page.click("[data-task-view=" + view + "]");
      await page.waitForSelector("#" + view + "-panel");
    }
    for (const tab of ["planning", "chat", "tasks"]) {
      await page.click("[data-main-tab=" + tab + "]");
      await page.waitForSelector("[data-index-tab-panel=" + tab + "]");
    }

    await page.click("[data-main-tab=character]");
    await page.waitForSelector("#active-task-list:has-text('Sample task')");
    await page.waitForSelector("#ability-tags .ability-tag");
    await page.click("[data-main-tab=map]");
    await page.waitForSelector("#skill-tree-links path", { state: "attached" });
    const node = page.locator("[data-skill-node]").nth(1);
    await node.click();
    assert.equal(await node.getAttribute("aria-expanded"), "true");
    await page.setViewportSize({ width: 390, height: 844 });
    await visit("/map.html");
    await page.waitForSelector("[data-main-tab=map].active");
    await page.waitForSelector("#skill-tree-links path", { state: "attached" });
    await visit("/skill-tree");
    await page.click(".st-children .st-node-row");
    await page.waitForSelector("#st-detail.open h2");
    await page.waitForSelector("#st-detail-content:has-text('前置依赖')");
    await page.keyboard.press("Escape");
    await page.waitForSelector("#st-detail.open", { state: "detached" });
    await visit("/design/");
    await page.waitForSelector("#architecture p");
    await visit("/character.html");
    await page.waitForSelector("#active-task-list:has-text('Sample task')");
    assert.ok(stateReads >= 6);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
