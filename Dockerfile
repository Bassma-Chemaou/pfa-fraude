# Dockerfile – Version en ligne de la plateforme (un seul service : API FastAPI + site React).
# Utilisé par Render (voir render.yaml et DEPLOIEMENT.md). Test sur le PC :
#   docker build -t pfa-fraude .
#   docker run -p 8000:8000 -e GEMINI_API_KEY=... pfa-fraude     puis http://localhost:8000

# 1) Compiler le site React
FROM node:22-slim AS site
WORKDIR /site
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) Serveur Python
FROM python:3.12-slim
WORKDIR /app
COPY requirements-deploiement.txt .
RUN pip install --no-cache-dir -r requirements-deploiement.txt
COPY backend/ backend/
COPY ml/ ml/
COPY data/demo.db data/demo.db
COPY --from=site /site/dist frontend/dist

# Scores précalculés (pas de XGBoost ni de PaySim sur le serveur) ; la base de démo est copiée
# au démarrage dans /tmp (le disque des offres gratuites est effacé à chaque redémarrage).
ENV PFA_MOTEUR=precalcule \
    PFA_BASE=/tmp/plateforme.db \
    PFA_BASE_INITIALE=/app/data/demo.db \
    PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn backend.api:app --host 0.0.0.0 --port ${PORT}"]
