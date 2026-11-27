FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home supportdesk
COPY . .
RUN mkdir -p /data && chown -R supportdesk:supportdesk /data /app
USER supportdesk
ENV SUPPORTDESK_DATA=/data
EXPOSE 5057
CMD ["gunicorn", "--bind", "0.0.0.0:5057", "--workers", "1", "--threads", "4", "--access-logfile", "-", "app:app"]
