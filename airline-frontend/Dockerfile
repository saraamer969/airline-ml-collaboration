FROM node:22-alpine AS build

WORKDIR /app

COPY airline-frontend/package*.json ./

RUN npm ci

COPY airline-frontend/ ./

RUN npm run build

FROM nginx:alpine

COPY airline-frontend/nginx.conf /etc/nginx/conf.d/default.conf

COPY --from=build /app/dist/airline-frontend/browser /usr/share/nginx/html

EXPOSE 4200

CMD ["nginx", "-g", "daemon off;"]
