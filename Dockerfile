FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set work directory
WORKDIR /app

# Install system dependencies (e.g., for psycopg2 and weasyprint)
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    python3-dev \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt /app/
# Ensure psycopg2-binary, celery, and redis are installed
RUN pip install --upgrade pip && \
    pip install -r requirements.txt && \
    pip install psycopg2-binary gunicorn celery redis

# Copy project
COPY src/ /app/

# Create a non-root user to run the app
RUN adduser --disabled-password --gecos '' imsuser
RUN chown -R imsuser:imsuser /app
USER imsuser

# Expose port
EXPOSE 8000
