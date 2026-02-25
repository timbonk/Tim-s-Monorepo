module.exports = {
  testDir: "/e2e",
  testMatch: ["**/*.e2e.spec.js"],
  timeout: 180000,
  retries: 1,
  outputDir: "/e2e/artifacts",
  use: {
    baseURL: "http://edge:3000",
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
};
