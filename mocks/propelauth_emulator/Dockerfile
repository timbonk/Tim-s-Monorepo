FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY mocks/propelauth_emulator/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY mocks/propelauth_emulator/app.py /app/app.py
COPY docker/ssl/propelauth-mock-tls.key /app/keys/propelauth-mock-tls.key
COPY docker/ssl/propelauth-mock-tls.pub.pem /app/keys/propelauth-mock-tls.pub.pem

EXPOSE 4010

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "4010"]
