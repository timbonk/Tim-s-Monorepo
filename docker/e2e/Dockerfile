FROM mcr.microsoft.com/playwright:v1.51.1-jammy

WORKDIR /e2e

COPY docker/e2e/package.json /e2e/package.json
RUN npm install --no-audit --no-fund

COPY docker/e2e/playwright.config.cjs /e2e/playwright.config.cjs
COPY docker/e2e/dashboard.e2e.spec.js /e2e/dashboard.e2e.spec.js

CMD ["npx", "playwright", "test", "--config=/e2e/playwright.config.cjs"]
