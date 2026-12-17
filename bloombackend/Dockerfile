FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system bloom && useradd --system --gid bloom --home-dir /app bloom
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=bloom:bloom app ./app
COPY --chown=bloom:bloom uploads ./uploads
COPY --chown=bloom:bloom generate_vapid_keys.py .
RUN mkdir -p /data/photos /app/uploads/plants && chown -R bloom:bloom /data /app/uploads

USER bloom
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
