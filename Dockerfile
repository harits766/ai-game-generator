FROM python:3.13-slim
WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY core core
COPY api api
COPY data/ml data/ml
COPY data_engineering/catalog data_engineering/catalog
RUN useradd app && mkdir -p data/runtime && chown -R app data/runtime
USER app
ENV COMMERCIAL_MODE=1
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
