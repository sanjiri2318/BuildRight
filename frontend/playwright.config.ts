import { defineConfig, devices } from "@playwright/test";

const python = process.env.PYTHON ?? "python";
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  use: {
    baseURL: "http://127.0.0.1:8123", trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.CHROME, args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", ...(process.env.CI || process.env.CHROME ? ["--no-sandbox"] : [])] },
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 860 } } },
    { name: "phone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command: `${python} -m uvicorn app.main:app --port 8123 --log-level warning`, cwd: "../backend", url: "http://127.0.0.1:8123/",
    env: { BUILDRIGHT_DB: "sqlite:///./data/e2e.db", BUILDRIGHT_SECRET: "only-for-browser-tests-0123456789abcdef" },
  },
});
