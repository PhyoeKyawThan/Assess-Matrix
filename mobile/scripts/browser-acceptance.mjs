// Run against a newly seeded, disposable SyntheticClassroom/Review fixture only.
// This starts a separate Chrome profile; it never uses the user's Chrome cookies.
import { chromium } from "playwright";
import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
import path from "node:path";

const base = new URL(process.env.ASSESS_BROWSER_BASE || "http://127.0.0.1:8769");
assert.equal(base.protocol, "http:");
assert.equal(base.hostname, "127.0.0.1", "Use an isolated loopback-only fixture.");
assert.equal(process.env.ASSESS_BROWSER_SYNTHETIC, "1", "Explicit synthetic fixture opt-in required.");
const out = path.resolve(process.env.ASSESS_BROWSER_RECORD_DIR || "/tmp/assess-matrix-browser-acceptance");
await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel: "chrome", headless: true, chromiumSandbox: true, slowMo: 100 });
const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: {dir: out, size: {width: 1280, height: 720}}, acceptDownloads: true });
const page = await context.newPage();
const failures = [];
page.on("pageerror", error => failures.push(error.message));
await context.route("**/*", async route => {
  const url = new URL(route.request().url());
  if (url.origin === base.origin || ["blob:", "data:"].includes(url.protocol)) await route.continue();
  else await route.abort();
});
const button = name => page.getByRole("button", { name, exact: true });
const link = name => page.getByRole("link", { name, exact: true }).first();
const choice = (name, label) => page.getByRole("combobox", { name, exact: true }).selectOption({ label });
const visible = async text => { await page.getByText(text, { exact: true }).first().waitFor({ timeout: 15000 }); };
const pause = () => page.waitForTimeout(650); // Video readability only; assertions wait on visible state.
const offer = "SYN301 · Synthetic Assessment Module / semester 3 / A (term 1)";
async function login(email, role, home) {
  await page.goto(new URL("/sign-in", base).href);
  await page.getByLabel("Email address", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill("Synthetic-Password-482!");
  await choice("Sign in as", role);
  await button("Sign in").click();
  await page.waitForURL(new URL(home, base).href);
  await visible("Assess Matrix");
  await pause();
}
async function logout() {
  await button("Sign out").click();
  await page.waitForURL(new URL("/sign-in", base).href);
}

try {
  await login("tasks.student@example.invalid", "Student", "/student");
  await link("Assessment tasks").click();
  await visible("Synthetic reading response");
  await button("Open submission").click();
  await page.getByLabel("Text response", { exact: true }).fill("Synthetic end-to-end browser submission.");
  await button("Submit new version").click();
  await visible("Submission saved and versioned.");
  await pause();
  console.log("PASS student submission and immutable version");
  await logout();

  await login("tasks.lecturer@example.invalid", "Lecturer", "/lecturer");
  await link("Submissions").click();
  await choice("Offering", offer);
  await choice("Activity", "TASK-01 · Synthetic reading response (10.00 marks)");
  await visible("Synthetic end-to-end browser submission.");
  await pause();
  console.log("PASS assigned lecturer submission review");
  await link("Markbook").click();
  await choice("Offering", offer);
  for (const [title, amount, feedback] of [
    ["TASK-01 · Synthetic reading response (10.00 marks)", "8.50", "Good synthetic reading response."],
    ["TASK-02 · Synthetic lab notes (10.00 marks)", "9.00", "Good synthetic lab notes."],
  ]) {
    await choice("Assessment", title);
    await choice("Student", "Roll 3CS1");
    await choice("Grading state", "graded");
    await page.getByLabel("Marks obtained", { exact: true }).fill(amount);
    await page.getByLabel("Feedback", { exact: true }).fill(feedback);
    await button("Save mark").click();
    await visible("Mark saved. It remains private until release.");
    await pause();
    await button("Review release").click();
    await button("Confirm release of eligible marks").click();
    await visible("Marks released.");
    await pause();
  }
  console.log("PASS two direct grades and explicit feedback release");
  await link("Submit results").click();
  await choice("Class offering", offer);
  await choice("Assessment to review", "TASK-01 · Synthetic reading response (10.00)");
  await visible("Roll 3CS1");
  await visible("8.50 / 10.00");
  await pause();
  await button("Submit completed sheet").click();
  await visible("submitted");
  await pause();
  console.log("PASS result review and submission");
  await logout();

  await login("affairs@example.invalid", "Student Affairs", "/student-affairs");
  await link("Result review").click();
  await choice("Class offering", offer);
  await choice("Assessment to review", "TASK-02 · Synthetic lab notes (10.00)");
  await visible("9.00 / 10.00");
  await pause();
  await button("Verify evidence").click();
  await visible("verified");
  await pause();
  await button("Lock verified evidence").click();
  await visible("locked");
  await pause();
  await button("Load eligible locked sheets").click();
  await button("Prepare publication").click();
  await visible("Publication prepared; nothing has been published.");
  await button("Review publication").click();
  await pause();
  await button("Confirm manual publication").click();
  await visible("Official results published.");
  await pause();
  for (const [format, label] of [["pdf", "Download PDF report"], ["xlsx", "Download Excel report"]]) {
    const getting = page.waitForEvent("download");
    await button(label).click();
    const download = await getting;
    const filename = path.join(out, "synthetic-publication." + format);
    await download.saveAs(filename);
    const bytes = await readFile(filename);
    assert(bytes.length > 500);
    assert(bytes.subarray(0, format === "pdf" ? 5 : 2).toString() === (format === "pdf" ? "%PDF-" : "PK"));
  }
  console.log("PASS Student Affairs verification, lock, manual publication and PDF/XLSX downloads");
  await logout();

  await login("tasks.student@example.invalid", "Student", "/student");
  await visible("17.50 / 20.00");
  await visible("87.50%");
  await page.screenshot({ path: path.join(out, "student-progress.jpg"), type: "jpeg" });
  await link("Official results").click();
  await visible("17.50 / 20.00");
  await visible("8.50 / 10.00");
  await visible("9.00 / 10.00");
  await page.screenshot({ path: path.join(out, "student-official-result.jpg"), type: "jpeg", fullPage: true });
  await page.waitForTimeout(1800);
  await link("Assessment tasks").click();
  await button("View or revise submission").click();
  await visible("Synthetic end-to-end browser submission.");
  await pause();
  await link("Official results").click();
  await visible("17.50 / 20.00");
  await page.waitForTimeout(1800);
  assert.deepEqual(failures, [], "No uncaught browser exceptions");
  console.log("PASS published immutable student total, progress and persistent history");
} finally {
  await context.close();
  const video = await page.video()?.path();
  if (video) console.log("Chrome recording:", video);
  await browser.close();
}
