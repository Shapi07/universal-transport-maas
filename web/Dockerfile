FROM node:24-bookworm-slim AS builder
WORKDIR /ui
COPY package*.json ./
RUN npm ci
COPY . .
ENV BUILD_STANDALONE=1 LEZDEZHET_API_URL=http://backend:8000 NEXT_TELEMETRY_DISABLED=1
RUN npm run build
FROM node:24-bookworm-slim
WORKDIR /ui
COPY --from=builder /ui/.next/standalone ./
COPY --from=builder /ui/.next/static ./.next/static
COPY --from=builder /ui/public ./public
ENV HOSTNAME=0.0.0.0 PORT=3000
USER node
CMD ["node", "server.js"]
