FROM python:3.12-slim
RUN pip install --no-cache-dir docker prometheus_client
COPY exporter.py /exporter.py
CMD ["python", "/exporter.py"]
