FROM node:24-bookworm-slim AS build

WORKDIR /opt/thinkfirst/frontend
ARG VITE_API_BASE_URL
COPY frontend/ ./
RUN npm ci --cache /tmp/thinkfirst-npm \
    && npm run build \
    && chmod -R a+rX dist \
    && rm -rf node_modules /tmp/thinkfirst-npm

FROM nginx:1.28-alpine
COPY frontend/nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /opt/thinkfirst/frontend/dist/ /usr/share/nginx/html/
EXPOSE 8080
