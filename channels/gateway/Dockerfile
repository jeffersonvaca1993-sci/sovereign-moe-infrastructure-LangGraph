FROM python:3.10-slim

WORKDIR /app

# Install dependencies
# Install dependencies
# requirements.txt not present, installing via args
RUN pip install --no-cache-dir fastapi uvicorn httpx python-multipart python-dotenv websockets jinja2

# Copy code
COPY server /app/server
COPY widget /app/widget

# Expose port
EXPOSE 8001

# Run uvicorn
CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8001"]
