# ---- Stage 1: Build (Wolfi OS with Python 3.12) ----
FROM cgr.dev/chainguard/wolfi-base:latest AS builder

# Install Python 3.12, pip, and build tools
RUN apk update && apk add --no-cache python-3.12 py3.12-pip py3.12-virtualenv build-base

WORKDIR /app

# Create Python 3.12 virtual environment outside /app so dev volume mounts do not shadow it
RUN python3.12 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Stage 2: Runtime (Wolfi OS Minimal Container) ----
FROM cgr.dev/chainguard/wolfi-base:latest

# Install minimal Python 3.12 runtime
RUN apk update && apk add --no-cache python-3.12

WORKDIR /app

# Copy virtualenv and Django backend code
COPY --from=builder /opt/venv /opt/venv
COPY manage.py ./
COPY core/ ./core/
COPY accounts/ ./accounts/
COPY doctors/ ./doctors/
COPY appointments/ ./appointments/
COPY compliance/ ./compliance/
COPY notifications/ ./notifications/
COPY services/ ./services/
COPY docker-entrypoint.sh ./

RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod +x /app/docker-entrypoint.sh \
    && mkdir -p /app/uploads/approval_docs /app/staticfiles

ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "120"]
