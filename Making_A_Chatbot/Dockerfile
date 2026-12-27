FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd app && chown -R app /app
USER app
CMD ["sh","-c","gunicorn -b 0.0.0.0:${PORT:-8000} 'app:create_app()'"]
