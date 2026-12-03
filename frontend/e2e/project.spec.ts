import { expect, test } from "@playwright/test";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const screenshots = process.env.P20_SCREENSHOT_DIR || fileURLToPath(new URL("../../docs/screenshots", import.meta.url));

test("drives the MCP console and documents the running application", async ({ page }) => {
  const key = process.env.P20_OPERATOR_KEY;
  if (!key) throw new Error("P20_OPERATOR_KEY is required for end-to-end testing");
  const failures: string[] = [];
  page.on("pageerror", (error) => failures.push(error.message));

  await page.goto("/");
  await page.getByLabel("API key", { exact: true }).fill(key);
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  await expect(page.getByText("Connected workspace")).toBeVisible();
  await expect(page.getByRole("heading", { name: "What this server offers" })).toBeVisible();
  await expect(page.locator(".capability-grid")).toContainText("simulate_remote_call");
  await page.screenshot({ path: join(screenshots, "capabilities.png"), fullPage: true });

  // Tool console: a read-only call succeeds with isError false.
  await page.getByRole("button", { name: "Tool Console", exact: true }).click();
  await page.getByRole("button", { name: "Call tool", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "isError: false" })).toBeVisible({ timeout: 15000 });
  await expect(page.locator(".exchange-card")).toContainText("tools/call");

  // A side-effect call with the same idempotency key is replayed, not written twice.
  await page.getByLabel("Tool", { exact: true }).selectOption("add_case_note");
  await page.getByRole("button", { name: "Call tool", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "isError: false" })).toBeVisible({ timeout: 15000 });
  await page.getByRole("button", { name: "Call tool", exact: true }).click();
  await expect(page.getByLabel("Latest response")).toContainText("replayed", { timeout: 15000 });

  // Deadline and retry: a flaky dependency times out once, then succeeds on a bounded retry.
  await page.getByLabel("Tool", { exact: true }).selectOption("simulate_remote_call");
  await page.getByRole("button", { name: "Call tool", exact: true }).click();
  await expect(page.locator(".attempt-list")).toContainText("Attempt 2: succeeded", { timeout: 15000 });
  await page.screenshot({ path: join(screenshots, "tool-console.png"), fullPage: true });

  // Unknown outcome is reported, not retried.
  await page.getByLabel("Arguments").fill('{"scenario":"unknown_outcome","deadline_ms":500,"max_retries":2}');
  await page.getByRole("button", { name: "Call tool", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("unknown_remote_outcome", { timeout: 15000 });
  await expect(page.locator(".attempt-list")).toHaveCount(1);

  // Cases and the audit trail.
  await page.getByRole("button", { name: "Cases & Audit", exact: true }).click();
  await expect(page.getByRole("table", { name: "Cases" })).toContainText("CASE-1001");
  await expect(page.getByRole("table", { name: "Audit events" })).toContainText("tool.add_case_note");
  await page.screenshot({ path: join(screenshots, "cases-audit.png"), fullPage: true });

  // Knowledge Base, in menu order.
  await page.getByRole("button", { name: "About this Project", exact: true }).click();
  await expect(page.getByRole("heading", { name: "About this Project" })).toBeVisible();
  await page.screenshot({ path: join(screenshots, "knowledge-base.png"), fullPage: true });
  await page.getByRole("button", { name: "Code Explained", exact: true }).click();
  await expect(page.locator(".source-code")).toContainText("idempotency_key", { timeout: 15000 });
  await page.screenshot({ path: join(screenshots, "code-explained.png"), fullPage: true });
  await page.getByRole("button", { name: "Tools & Frameworks", exact: true }).click();
  await page.getByRole("button", { name: "Term Glossary", exact: true }).click();
  await expect(page.getByText("Model Context Protocol (MCP)")).toBeVisible();
  await page.getByRole("button", { name: "API Explorer", exact: true }).click();
  await expect(page.getByRole("table", { name: "API operations" })).toContainText("/mcp");
  await page.screenshot({ path: join(screenshots, "api-explorer.png"), fullPage: true });

  // Check My Understanding sits at the bottom of the menu and grades a full track.
  await page.getByRole("button", { name: "Check My Understanding", exact: true }).click();
  const questions = page.locator(".question-list > article");
  await expect(questions).toHaveCount(7);
  for (let index = 0; index < 7; index += 1) {
    await questions.nth(index).locator(".answers button").first().click();
  }
  await page.getByRole("button", { name: /Check all 7 answers/ }).click();
  await expect(page.getByRole("status")).toContainText("correct");
  await page.screenshot({ path: join(screenshots, "understanding.png"), fullPage: true });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Capabilities", exact: true }).click();
  await page.screenshot({ path: join(screenshots, "mobile.png"), fullPage: true });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  expect(failures).toEqual([]);
});
