# syntax=docker/dockerfile:1.6
FROM node:24-alpine as builder

WORKDIR /app

COPY workflows/frontend/package.json workflows/frontend/yarn.lock ./workflows/frontend/
COPY analytics_service/package.json analytics_service/yarn.lock ./analytics_service/

# install deps for build
WORKDIR /app/workflows/frontend
RUN --mount=type=secret,id=npm_token \
    --mount=type=secret,id=nucleo_license_key \
    NPM_TOKEN="$(cat /run/secrets/npm_token)" && \
    export NUCLEO_LICENSE_KEY="$(cat /run/secrets/nucleo_license_key)" && \
    [ -n "$NPM_TOKEN" ] && \
    printf "//registry.npmjs.org/:_authToken=%s\n" "$NPM_TOKEN" > .npmrc && \
    yarn install --frozen-lockfile && \
    rm -f .npmrc

#
WORKDIR /app
COPY workflows/frontend ./workflows/frontend
COPY analytics_service ./analytics_service

# build (also installs analytics_service deps)
WORKDIR /app/workflows/frontend
ENV NEXT_OUTPUT_STANDALONE=true
ARG FRONTEND_ENV_FILE=.env.compose
COPY ${FRONTEND_ENV_FILE} /tmp/frontend_env
RUN sh -c '\
      set -a && . /tmp/frontend_env && set +a && \
      yarn build \
    '
RUN rm -f /tmp/frontend_env

# copy public and dist/static to standalone server
RUN mkdir -p /app/workflows/frontend/dist/standalone/public \
             /app/workflows/frontend/dist/standalone/dist && \
    cp -r /app/workflows/frontend/public/. /app/workflows/frontend/dist/standalone/public/ && \
    cp -r /app/workflows/frontend/dist/static /app/workflows/frontend/dist/standalone/dist/static

FROM node:24-alpine AS runner
WORKDIR /app
COPY --from=builder /app/workflows/frontend/dist/standalone ./

CMD ["node", "server.js"]
