FROM python:3.9-slim-buster

WORKDIR /app

# Install system dependencies if needed (e.g., for TimescaleDB client libraries)
# RUN apt-get update && apt-get install -y --no-install-recommends \
#     libpq-dev \
#     && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Command to run your application (will be overridden by docker-compose)
CMD ["python", "src/main.py"]