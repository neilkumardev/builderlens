FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml alembic.ini ./
COPY builderlens builderlens
COPY server server
RUN pip install --no-cache-dir -e '.[server,ai]'
RUN useradd --create-home app
USER app
CMD ["sh", "-c", "alembic upgrade head && uvicorn server.app:app --host 0.0.0.0 --port 8000"]
