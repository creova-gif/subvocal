# Subvocal web — Next.js standalone runtime for container hosts.
# Standalone output needs .next/static + public/ copied alongside
# server.js — handled in the build stage.
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY . .
RUN npm run build && \
    cp -r .next/static .next/standalone/.next/ && \
    cp -r public .next/standalone/

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
EXPOSE 3000
CMD ["node", "server.js"]
