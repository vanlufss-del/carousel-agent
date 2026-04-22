FROM ghcr.io/puppeteer/puppeteer:24.5.0

WORKDIR /app
USER root

COPY package.json ./
RUN npm install --omit=dev

COPY . .

ENV PORT=3000 \
    SKILL_DIR=/skill \
    NODE_ENV=production

EXPOSE 3000

CMD ["node", "server.js"]
