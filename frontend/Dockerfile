# ---------- stage 1: build the Angular production bundle ----------
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# ---------- stage 2: serve with nginx (and proxy /api to PHP) ----------
FROM nginx:1.27-alpine
LABEL org.opencontainers.image.title="airline-frontend" \
      org.opencontainers.image.description="Angular UI for the airline satisfaction platform"
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY docker/40-runtime-env.sh /docker-entrypoint.d/40-runtime-env.sh
RUN chmod +x /docker-entrypoint.d/40-runtime-env.sh
COPY --from=build /app/dist/airline-frontend/browser /usr/share/nginx/html
ENV BACKEND_UPSTREAM=http://backend-php:80 API_BASE_URL=""
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=5s --retries=5 CMD wget -qO- http://127.0.0.1/ >/dev/null || exit 1
