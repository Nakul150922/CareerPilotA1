FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY frontend ./frontend
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser
WORKDIR /app/backend
EXPOSE 8000
# Secrets (e.g. ANTHROPIC_API_KEY) are passed at runtime: docker run --env-file .env ...
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
