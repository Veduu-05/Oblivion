# The whole site in one image: the website answers visitors, the API listens only inside the container.
FROM node:24-slim AS web
WORKDIR /build
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web .
ENV API_URL=http://127.0.0.1:8000
RUN npm run build

FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 FASTEMBED_CACHE_PATH=/srv/models \
    NODE_ENV=production API_URL=http://127.0.0.1:8000 \
    MALLOC_ARENA_MAX=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
COPY --from=web /usr/local/bin/node /usr/local/bin/node
RUN node --version

WORKDIR /srv/api
COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# The search model ships in the image, so nothing is downloaded when the site starts.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"
COPY apps/api/alembic.ini ./
COPY apps/api/migrations migrations
COPY apps/api/app app

COPY --from=web /build/.next/standalone /srv/web
COPY --from=web /build/.next/static /srv/web/.next/static
COPY deploy/start.sh /srv/start.sh

RUN useradd --system app
USER app
EXPOSE 3000
CMD ["bash", "/srv/start.sh"]
