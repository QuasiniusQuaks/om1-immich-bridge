FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Copy vendored om-tether (pinned, MIT license — see vendor/omtether-LICENSE)
COPY vendor/ ./vendor/

# Create non-root user
RUN useradd --create-home --uid 1000 appuser && \
    mkdir -p /data/om1/import/fotos /data/om1/import/videos /data/om1/.staging /state && \
    chown -R appuser:appuser /data /state /app

USER appuser

# Expose web port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')" || exit 1

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
