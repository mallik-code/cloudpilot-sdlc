# syntax=docker/dockerfile:1.7
# Two stages: Node builds the static bundle; unprivileged nginx serves it on :8080.
# Runtime configuration (API URL, sign-in settings, CSP) is written at container start,
# so the same image is promoted from dev to prod.

FROM node:22.21-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund --ignore-scripts
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.29-alpine AS runtime
USER root
RUN apk upgrade --no-cache \
    && rm -f /etc/nginx/conf.d/default.conf
COPY nginx/default.conf.template /etc/nginx/fta/default.conf.template
COPY nginx/40-fta-runtime-config.sh /docker-entrypoint.d/40-fta-runtime-config.sh
COPY --from=build /app/dist /usr/share/nginx/html
RUN chmod 0755 /docker-entrypoint.d/40-fta-runtime-config.sh \
    && rm -f /usr/share/nginx/html/config.js \
    && chown -R 101:101 /usr/share/nginx/html /etc/nginx/conf.d
USER 101

ARG GIT_SHA=unknown
ARG BUILD_TIME=unknown
ENV GIT_SHA=$GIT_SHA \
    BUILD_TIME=$BUILD_TIME \
    API_BASE_URL=http://localhost:8080 \
    AUTH_MODE=dev \
    ENVIRONMENT=local \
    FIREBASE_API_KEY= \
    FIREBASE_AUTH_DOMAIN= \
    FIREBASE_PROJECT_ID= \
    GOOGLE_SIGN_IN=false
EXPOSE 8080
