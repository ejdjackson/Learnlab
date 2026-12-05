FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY . /app
ENV FLASK_APP=app.py
EXPOSE 5002
# Production: apply migrations, then serve with gunicorn. Local compose overrides this with the debug server.
CMD ["sh", "-c", "flask db upgrade && gunicorn -w 2 -b 0.0.0.0:${PORT:-5002} app:app"]
