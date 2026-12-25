FROM python:3.12-slim
RUN pip install --no-cache-dir fastapi uvicorn xgboost-cpu pandas
WORKDIR /srv
COPY ml/features.py serving/api.py ./
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
