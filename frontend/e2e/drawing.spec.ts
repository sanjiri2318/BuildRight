import { expect, test, type Page } from "@playwright/test";
import { name } from "../src/drawing/words";

/** A plan with four rooms, named and measured, drawn on a canvas and handed over as a PNG. */
const picture = (page: Page) => page.evaluate(() => {
  const c = document.createElement("canvas"), x = c.getContext("2d")!;
  c.width = 1000; c.height = 1200; x.fillStyle = "#fff"; x.fillRect(0, 0, 1000, 1200); x.strokeStyle = "#111"; x.lineWidth = 14; x.fillStyle = "#111"; x.textAlign = "center";
  const line = (...p: number[]) => { x.beginPath(); x.moveTo(p[0], p[1]); x.lineTo(p[2], p[3]); x.stroke(); };
  line(100, 93, 100, 1107); line(900, 93, 900, 1107); line(93, 100, 907, 100); line(93, 1100, 550, 1100); line(650, 1100, 907, 1100);
  line(100, 500, 200, 500); line(300, 500, 650, 500); line(750, 500, 900, 500); line(400, 100, 400, 500); line(400, 500, 400, 700); line(400, 800, 400, 1100);
  for (const [t, s, a, b] of [["KITCHEN", "11'0\" x 14'9\"", 250, 300], ["BED ROOM", "18'9\" x 14'9\"", 650, 300], ["STORE", "11'0\" x 22'0\"", 250, 760], ["HALL", "18'9\" x 22'0\"", 650, 800]] as const) { x.font = "30px sans-serif"; x.fillText(t, a, b); x.font = "26px sans-serif"; x.fillText(s, a, b + 40); }
  return c.toDataURL("image/png").split(",")[1];
});

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await page.getByText("Create an account").click();
  await page.locator("[name=email]").fill(`d${Date.now()}${Math.random().toString(36).slice(2, 7)}@example.com`);
  await page.locator("[name=password]").fill("a long password");
  await page.locator("main .primary").click();
  const size = page.locator(".plot-form input[type=number]");
  await size.nth(0).fill("50"); await size.nth(1).fill("70");
  await page.getByRole("button", { name: "Show what I can build" }).click();
  await page.locator(".up-open:visible").first().click();
});

test("a picture of a plan becomes the house", async ({ page }) => {
  await page.locator(".draw-file input").setInputFiles({ name: "plan.png", mimeType: "image/png", buffer: Buffer.from(await picture(page), "base64") });
  await expect(page.locator(".draw-corner")).toHaveCount(4);
  await page.getByRole("button", { name: "Find the rooms" }).click();
  await expect(page.locator(".draw-room")).toHaveCount(4);
  await expect(page.locator(".draw-room", { hasText: "Kitchen" })).toContainText("11'0\" × 14'9\"", { timeout: 60_000 });      // read from the picture
  await expect(page.locator(".draw-room", { hasText: "Store" })).toHaveCount(1);
  await expect(page.locator(".draw-door")).toHaveCount(4);
  await page.getByRole("button", { name: "Make my plan" }).click();
  await expect(page.locator(".draw-bad")).toContainText("road");
  await page.locator(".draw-road.at-bottom").click();
  const answer = page.waitForResponse((r) => r.url().includes("/operations") && r.ok());
  await page.getByRole("button", { name: "Make my plan" }).click();
  const { plan } = await (await answer).json(), by = Object.fromEntries(plan.rooms.map((r: { id: string }) => [r.id, r]));
  await expect(page.locator(".draw")).toHaveCount(0);
  expect([by.kitchen_1.w, by.kitchen_1.h, by.hall_1.w, by.hall_1.h]).toEqual([3.353, 4.496, 5.715, 6.706]);
  expect(by.passage_1.label).toBe("Store");
  expect(by.hall_1.x).toBeLessThan(by.passage_1.x);          // the road is north, so the house is seen turned round, not mirrored
  expect(plan.doors.some((d: { room: string; to: string | null }) => d.room === "hall_1" && d.to === null)).toBe(true);
});

test("rooms drawn by hand, on two floors", async ({ page }) => {
  await page.getByRole("button", { name: "No drawing" }).click();
  await page.getByRole("button", { name: "One above the other" }).click();
  await page.getByRole("button", { name: "Side by side" }).click();
  await expect(page.locator(".draw-room")).toHaveCount(3);
  await page.getByLabel("This room is").selectOption("stair");
  await page.locator(".draw-form .quiet").click();
  await page.locator(".draw-room").nth(1).click({ force: true });
  await page.getByLabel("This room is").selectOption("kitchen");
  await page.getByLabel("Left to right").fill("rubbish");
  await expect(page.locator(".draw-bad")).toBeVisible();
  await page.getByLabel("Left to right").fill("");
  await page.locator(".draw-form .quiet").click();
  await page.locator(".draw-road.at-bottom").click();
  await page.getByRole("button", { name: "Doors" }).click();
  await page.getByRole("button", { name: "Add a floor" }).click();
  await page.getByRole("button", { name: "No drawing" }).click();
  await page.getByRole("button", { name: "Make my plan" }).click();
  await expect(page.locator(".draw")).toHaveCount(0, { timeout: 30_000 });
  await expect(page.locator(".stage-bar").getByRole("button", { name: "Floor 1" })).toBeVisible();
});

test("a size that lost its foot mark is worked out from the other rooms, or left empty", async () => {
  const room = (box: [number, number, number, number]) => ({ box, kind: "hall" as const, across: null, down: null, spaces: 1, label: "" });
  const rooms = [room([0, 0, 0.5, 0.5]), room([0.5, 0, 1, 0.5]), room([0, 0.5, 0.5, 1]), room([0.5, 0.5, 1, 1])];
  const say = (text: string, x: number, y: number) => ({ text, at: [x, y] as [number, number] });
  const got = name(rooms, [say("BED ROOM 2", 0.2, 0.2), say("106\" x 117\"", 0.2, 0.25), say("HALL 10'6\" x 11'7\"", 0.7, 0.2), say("KITCHEN 106\" X 1177\"", 0.2, 0.7), say("STORE 13\" x 95\"", 0.7, 0.7)], 1.1);
  expect(got.map((r) => r.across && Math.round(r.across * 1000))).toEqual([3200, 3200, 3200, null]);
  expect(got.map((r) => r.down && Math.round(r.down * 1000))).toEqual([3531, 3531, 3531, null]);
});
