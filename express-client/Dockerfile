# Imagen ligera de Node.js para la aplicación Express
FROM docker.io/library/node:22-alpine

ENV NODE_ENV=production \
    PORT=3000 \
    BACKEND_URL=http://127.0.0.1:8000/api

WORKDIR /app

# Copiar manifiestos e instalar solo dependencias de producción
COPY package*.json ./
RUN npm install --omit=dev && npm cache clean --force

# Copiar código fuente con usuario sin privilegios (UID 1000)
COPY --chown=node:node . .

USER node

# En el Pod de Podman comparte localhost con Django (puerto 8000)
EXPOSE 3000

CMD ["node", "src/index.js"]
