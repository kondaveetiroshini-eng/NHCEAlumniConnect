FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt requirements-ml.txt requirements-server.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt -r requirements-ml.txt -r requirements-server.txt

COPY . .

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app app \
    && mkdir -p /app/instance/uploads /app/instance/outbox /app/ml/data \
                 /app/ml/mlartifacts /app/ml/mlflow-data /app/ml/reports \
    && chown -R app:app /app/instance /app/ml/data /app/ml/mlartifacts \
                        /app/ml/mlflow-data /app/ml/reports

USER app

EXPOSE 5000 8100
