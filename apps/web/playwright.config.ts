import { defineConfig } from "@playwright/test";

const baseURL = process.env.BASE_URL ?? "http://127.0.0.1:3017";
export default defineConfig({
  testDir: "tests",
  testMatch: "**/*.spec.ts",
  workers: 2,
  use: {
    baseURL,
    channel: process.env.PW_CHANNEL || "chrome",
    viewport: { width: 1366, height: 768 },
    actionTimeout: 7000,
    screenshot: "only-on-failure",
  },
  webServer: process.env.BASE_URL
    ? undefined
    : {
        command: "pnpm dev --hostname 127.0.0.1 --port 3017",
        url: baseURL + "/command-center",
        reuseExistingServer: true,
      },
});
