FROM node:24-bookworm-slim AS build

WORKDIR /opt/thinkfirst/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build && chmod -R a+rX dist

FROM nginx:1.28-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /opt/thinkfirst/frontend/dist/ /usr/share/nginx/html/
EXPOSE 8080
