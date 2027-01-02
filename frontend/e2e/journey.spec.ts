import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import type { View } from "../src/api/types";

const phone = (page: Page) => page.viewportSize()!.width < 600;
const pane = async (page: Page, name: string) => { if (phone(page)) await page.locator(".panes").getByRole("button", { name }).click(); };
const say = async (page: Page, text: string) => {
  await pane(page, "Chat");
  const before = await page.locator(".msg.ai:not(.working)").count();
  await page.locator(".chat textarea").fill(text);
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.locator(".msg.ai:not(.working)")).toHaveCount(before + 1, { timeout: 40_000 });
};

test.beforeEach(async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByText("Create an account").click();
  await page.locator("[name=email]").fill(`e${Date.now()}${Math.random().toString(36).slice(2, 7)}@example.com`);
  await page.locator("[name=password]").fill("a long password");
  await page.locator("main .primary").click();
  await expect(page.locator(".plot-form")).toBeVisible();
  expect(errors).toEqual([]);
});

test("a page from before an update loads itself again, once", async ({ page }) => {
  let pages = 0;
  page.on("request", (r) => { if (r.isNavigationRequest()) pages++; });
  await page.route("**/api/v1/projects*", async (route) => {
    const r = await route.fetch();
    await route.fulfill({ response: r, headers: { ...r.headers(), "x-app-version": "index-newer.js" } });
  });
  await page.getByLabel("Project name").fill("Kept house");
  await page.getByRole("button", { name: "Show what I can build" }).click();
  await expect.poll(() => pages).toBe(1);
  await expect(page.getByText("Kept house").first()).toBeVisible();
  await page.waitForTimeout(1500);
  expect(pages).toBe(1);
});

test("plot, chat, 2D, 3D, changes and downloads", async ({ page }) => {
  test.setTimeout(420_000);                         // a machine without a graphics card draws the 3D slowly
  await page.getByLabel("Project name").fill("Test house");
  await page.getByRole("button", { name: "Show what I can build" }).click();
  await expect(page.locator(".zone-label")).toHaveText("23'5½\" × 30'2\"");

  const answer = page.waitForResponse((r) => r.url().includes("/chat"));
  await say(page, "3BHK with two bathrooms, ground plus one, with car parking");
  const view = (await (await answer).json()) as View;
  expect(view.checks.filter((c) => c.status === "FAIL" || c.status === "WARN")).toEqual([]);

  // every pillar, door and window of the floor on screen is drawn where the plan has it
  await pane(page, "Plan");
  await expect(page.locator(".pillar")).toHaveCount(view.plan.columns.length);
  await expect(page.locator(".opening")).toHaveCount(view.drawing.openings.filter((o) => o.floor === 0).length);
  const kitchen = view.plan.rooms.find((r) => r.type === "kitchen")!;
  const box = page.locator(`[data-room=${kitchen.id}]`);
  expect(Number(await box.getAttribute("width"))).toBeCloseTo(kitchen.w, 6);
  expect(Number(await box.getAttribute("height"))).toBeCloseTo(kitchen.h, 6);

  // the same sizes in the table
  await pane(page, "Details");
  await page.getByRole("tab", { name: "Sizes" }).click();
  const size = `${Math.round(kitchen.w * 1000)} × ${Math.round(kitchen.h * 1000)}`;
  await expect(page.locator(".side tr", { hasText: "Kitchen" }).first()).toContainText(size);

  await pane(page, "Plan");
  await page.getByRole("button", { name: "3D", exact: true }).click();
  await expect(page.locator(".model canvas")).toBeVisible();
  await expect(page.getByRole("button", { name: "Outside", exact: true })).toHaveAttribute("aria-pressed", "true");
  // one click shows the whole house in another set of colours
  const set = page.locator(".paints.row").getByRole("button", { name: "Chettinad" });
  await set.click();
  await expect(set).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Evening" }).click();
  const [picture] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Save picture" }).click()]);
  expect(picture.suggestedFilename()).toMatch(/3D\.jpg$/);
  await page.getByRole("button", { name: "Floor 1", exact: true }).click();
  await page.getByLabel("Stand in").selectOption({ index: 1 });
  await expect(page.getByText("Drag to look around the room")).toBeVisible();
  await page.getByLabel("Stand in").selectOption("");
  await page.getByLabel("Cut the walls low").uncheck();
  await page.getByLabel("Show ceiling, fans and lights").check();
  await expect(page.locator(".model canvas")).toBeVisible();

  // walking inside: the gate opens, a click on the small plan goes upstairs, and Escape leads back
  await page.getByRole("button", { name: "Walk inside" }).click();
  await expect(page.locator(".walk canvas")).toBeVisible({ timeout: 20_000 });      // a slow computer needs a moment for the 3D
  await expect(page.locator(".walk-map .me")).toBeVisible();
  const middle = page.viewportSize()!;
  await page.waitForTimeout(1500);
  if (phone(page)) await page.mouse.click(middle.width / 2, middle.height * 0.7);
  else {
    // the first click gives the mouse to the walk, looking down brings the cross to the gate, and a click opens it
    await page.locator(".walk-start").click();
    await expect(page.locator(".walk-cross")).toBeVisible();
    await page.evaluate(() => document.dispatchEvent(new MouseEvent("mousemove", { movementY: 150 })));
    await expect(page.locator(".walk-label")).toHaveText("Open the gate", { timeout: 15_000 });
    await page.mouse.down(); await page.mouse.up();
  }
  await expect(page.locator(".walk-list")).toContainText("1/10", { timeout: 15_000 });
  if (!phone(page)) { await page.keyboard.press("Escape"); await expect(page.locator(".walk-start")).toBeVisible(); await page.waitForTimeout(500); }
  await page.locator(".walk-map").getByRole("button", { name: "Floor 1" }).click();
  await page.locator(".walk-map .go").last().click();
  await expect(page.locator(".walk-map").getByRole("button", { name: "Floor 1" })).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("Escape");
  await expect(page.locator(".walk")).toHaveCount(0);
  await page.getByRole("button", { name: "2D", exact: true }).click();

  await say(page, "add a window to bedroom 1 on the north");
  await pane(page, "Plan");
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("button", { name: "Redo" })).toBeEnabled();

  for (const [name, start] of [["DXF", "  0"], ["PDF", "%PDF"], ["PNG", "\u0089PNG"], ["Excel", "\u00ef\u00bb\u00bf"]]) {
    await page.getByRole("button", { name: "Download" }).click();
    const file = page.waitForEvent("download");
    await page.locator(".menu-list button", { hasText: name }).click();
    const d = await file;
    expect(d.suggestedFilename()).toBe(`Test house.${name === "Excel" ? "csv" : name.toLowerCase()}`);
    expect(readFileSync(await d.path(), "latin1").startsWith(start)).toBe(true);
  }

  await page.reload();
  await expect(page.locator(".top h1")).toHaveText("Test house");
});

test("terrace, its stairs, colours and tiles", async ({ page }) => {
  await page.getByRole("button", { name: "Show what I can build" }).click();
  await say(page, "1BHK with one bathroom");
  await expect(page.locator(".msg.ai:not(.working)").last()).toContainText("inside or outside the house?");
  const changed = () => page.waitForResponse((r) => r.request().method() === "POST" && r.ok()).then((r) => r.json()).then((v) => v as View);

  // the question has two buttons, and an answer moves the stairs
  let answer = changed();
  await page.locator(".chat").getByRole("button", { name: "Inside the house" }).click();
  let view = await answer;
  expect(view.plan.terrace!.stairs).toBe("inside");
  await expect(page.locator(".chat").getByRole("button", { name: "Inside the house" })).toHaveCount(0);
  await pane(page, "Plan");
  await page.getByRole("button", { name: "Terrace", exact: true }).click();
  answer = changed();
  await page.getByRole("button", { name: "Outside the house" }).click();
  view = await answer;
  expect(view.plan.terrace!.stairs).toBe("outside");

  await pane(page, "Details");
  await page.getByRole("tab", { name: "Colours" }).click();
  answer = changed();
  await page.locator(".side").getByRole("button", { name: "Navy and brass" }).click();
  expect((await answer).interior!.finish.paint).toBe("navy");
  await expect(page.locator(".side").getByRole("button", { name: "Navy and brass" })).toHaveAttribute("aria-pressed", "true");
});

test("furniture, wiring, pipes and doors", async ({ page }) => {
  await page.getByRole("button", { name: "Show what I can build" }).click();
  const answer = page.waitForResponse((r) => r.url().includes("/chat"));
  await say(page, "2BHK with one bathroom");
  const view = (await (await answer).json()) as View, fit = view.interior!;
  await pane(page, "Plan");
  await expect(page.locator(".item")).toHaveCount(fit.items.length);
  const bed = fit.items.find((i) => i.id === "bed_bedroom_1")!, first = page.locator("[data-item=bed_bedroom_1] rect").first();
  expect(Number(await first.getAttribute("width"))).toBeCloseTo(bed.art[0][3] as number - (bed.art[0][1] as number), 6);

  // the toilet type, from the drawing
  await page.locator("[data-item=toilet_bathroom_1]").click();
  const tools = page.locator(".tools");
  await expect(tools).toContainText("Toilet");
  await tools.getByLabel("Toilet type").selectOption("indian");
  await expect(tools).toContainText("440 × 580 mm");

  // which way a door opens
  await page.locator(".door .hit").last().click();
  await tools.getByRole("button", { name: "Outside" }).click();
  await expect(tools.getByRole("button", { name: "Outside" })).toHaveAttribute("aria-pressed", "true");

  await page.getByRole("button", { name: "Wiring" }).click();
  await expect(page.locator(".item")).toHaveCount(0);
  await expect(page.locator(".m-wire_light line").first()).toBeAttached();
  // a switch on the drawing turns its light on
  const main = fit.boards.find((b) => b.room === "hall_1" && b.kind !== "panel")!, light = main.keys.findIndex(([kind, point]) => kind === "switch" && point?.startsWith("light"));
  await page.locator(`.keys .board[aria-label='${main.name} Hall']`).first().focus();
  await page.keyboard.press("Enter");
  await page.locator(".walk-switch").nth(main.keys.slice(0, light).filter(([kind]) => kind === "switch" || kind === "big").length).click();
  await expect(page.locator(".glow")).toHaveCount(1);
  await page.locator(".walk-panel").getByRole("button", { name: "Close" }).click();
  await page.getByRole("button", { name: "Pipes" }).click();
  await expect(page.locator(".m-drain line").first()).toBeAttached();

  // the same choices for the whole house
  await pane(page, "Details");
  await page.getByRole("tab", { name: "Fittings" }).click();
  await page.getByLabel("Choose for").selectOption("");
  await page.getByLabel("Ceiling").selectOption("full");
  await page.locator("summary", { hasText: "Ceilings" }).click();
  await expect(page.locator(".part[open]", { hasText: "Ceilings" })).toContainText("2755");
  await page.locator("summary", { hasText: "Switchboards" }).click();
  await expect(page.locator(".fittings")).toContainText("6 A switch");
});

test("Tamil, and managing projects", async ({ page }) => {
  await page.getByRole("button", { name: "Show what I can build" }).click();
  await page.getByRole("button", { name: "தமிழ்" }).click();
  if (phone(page)) await page.locator(".panes button").first().click();
  await page.locator(".chat textarea").fill("2BHK வேண்டும், ஒரு குளியலறை, கார் நிறுத்த இடம்");
  await page.getByRole("button", { name: "அனுப்பு" }).click();
  await expect(page.locator(".msg.ai:not(.working)")).toContainText("சமையலறை", { timeout: 40_000 });

  await page.locator(".brand").click();
  await page.getByRole("button", { name: "English" }).click();
  const rows = page.locator(".project-list li");
  await rows.first().getByRole("button", { name: "Rename" }).click();
  await rows.first().getByLabel("Project name").fill("Second house");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(rows.first()).toContainText("Second house");
  await rows.first().getByRole("button", { name: "Duplicate" }).click();
  await expect(rows).toHaveCount(2);
  await rows.first().getByRole("button", { name: "Delete" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
  await expect(rows).toHaveCount(1);

  await page.getByRole("button", { name: "Delete my account" }).click();
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page.locator(".banner")).toContainText("not right");
  await page.getByLabel("Password").fill("a long password");
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page.locator(".login")).toBeVisible();
});

test("speaking fills the message box", async ({ page }) => {
  // The test browser has no speech service, so this stands in for it.
  await page.addInitScript(() => {
    class Fake {
      lang = ""; onresult: ((e: unknown) => void) | null = null; onerror: ((e: unknown) => void) | null = null; onend: (() => void) | null = null;
      start() { (window as unknown as { mic: Fake }).mic = this; }
      stop() { this.onend?.(); }
      abort() { this.onend?.(); }
    }
    Object.assign(window, { SpeechRecognition: Fake, webkitSpeechRecognition: Fake });
  });
  type Mic = { mic: { lang: string; onresult: (e: unknown) => void; onerror: (e: unknown) => void; onend: () => void } };
  const hear = (...parts: string[]) => page.evaluate((p) => (window as unknown as Mic).mic.onresult({ results: p.map((transcript) => [{ transcript }]) }), parts);
  await page.reload();
  await page.getByRole("button", { name: "Show what I can build" }).click();
  if (phone(page)) await pane(page, "Chat");
  const box = page.locator(".chat textarea");

  await box.fill("Please:");
  await page.getByRole("button", { name: "Speak" }).click();
  await expect(page.locator(".mic-note")).toContainText("Listening");
  expect(await page.evaluate(() => (window as unknown as Mic).mic.lang)).toBe("en-IN");
  await hear("two");
  await hear("two BHK", " with one bathroom");
  await expect(box).toHaveValue("Please: two BHK with one bathroom");
  await page.getByRole("button", { name: "Stop listening" }).click();
  await expect(page.locator(".mic-note")).toHaveCount(0);
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.locator(".msg.ai:not(.working)")).toContainText("Kitchen", { timeout: 40_000, ignoreCase: true });
  await hear("late words");
  await expect(box).toHaveValue("");

  await page.getByRole("button", { name: "Speak" }).click();
  await page.evaluate(() => { const { mic } = window as unknown as Mic; mic.onerror({ error: "not-allowed" }); mic.onend(); });
  await expect(page.locator(".mic-note")).toContainText("blocked");

  await page.getByRole("button", { name: "தமிழ்" }).click();
  await page.getByRole("button", { name: "பேசுங்கள்" }).click();
  expect(await page.evaluate(() => (window as unknown as Mic).mic.lang)).toBe("ta-IN");
  await hear("ஒரு பூஜை அறை சேர்");
  await expect(box).toHaveValue("ஒரு பூஜை அறை சேர்");
});

test("a house in the user's own words, and a fountain on the terrace", async ({ page }) => {
  test.setTimeout(180_000);
  await page.getByLabel("Project name").fill("Dream house");
  await page.locator(".plot-form input[type=number]").nth(0).fill("60");
  await page.locator(".plot-form input[type=number]").nth(1).fill("80");
  await page.getByRole("button", { name: "Show what I can build" }).click();
  await say(page, "i need 3bhk with wide car parking and garden around my house, buddha statue in the middle of the pond and back of that i need a swing, on left side i want pooja room like a temple, "
    + "right side open kitchen, wooden stairs, in between kitchen and stair a saibaba statue, in first floor another two master bed room with attached bathroom both in L shape with balcony opposite to the door");
  await expect(page.locator(".msg.ai").last()).toContainText("Buddha statue");
  await expect(page.locator(".msg.ai").last()).toContainText("Sai Baba statue");
  await pane(page, "Plan");
  await expect(page.locator(".yard")).not.toHaveCount(0);
  await say(page, "add a fountain in the terrace");
  await expect(page.locator(".msg.ai").last()).toContainText("Fountain (on the terrace)");
  await expect(page.locator(".msg.ai").last()).not.toContainText("inside or outside");
});
