#!/bin/bash
# deploy the champion model from the MLflow registry
set -e
.venv/bin/python ml/fetch.py
kubectl delete configmap forecast-model --ignore-not-found
kubectl create configmap forecast-model --from-file=build/model.json --from-file=build/version
kubectl apply -f k8s/forecast.yaml
kubectl rollout restart deployment/forecast
kubectl rollout status deployment/forecast --timeout=180s
