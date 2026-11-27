FROM node:24-bookworm-slim AS client
WORKDIR /app
RUN npm install -g pnpm@11.25.0
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY apps/client/package.json apps/client/package.json
RUN pnpm install --frozen-lockfile
COPY apps/client apps/client
RUN EXPO_NO_DOTENV=1 pnpm build:web

FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv==0.13.6
COPY services/api/pyproject.toml services/api/uv.lock ./services/api/
RUN uv sync --project services/api --frozen --no-dev
COPY services/api/app ./services/api/app
COPY --from=client /app/apps/client/dist ./apps/client/dist
ENV WEB_DIST=/app/apps/client/dist COOKIE_SECURE=true PORT=8000
EXPOSE 8000
CMD ["sh","-c","exec services/api/.venv/bin/python -m uvicorn app.main:app --app-dir services/api --host 0.0.0.0 --port ${PORT}"]
