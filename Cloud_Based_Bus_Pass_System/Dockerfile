FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd app
USER app
CMD ["sh","-c","gunicorn -b 0.0.0.0:${PORT:-8080} --workers 1 --threads 8 'app:create_app()'"]
