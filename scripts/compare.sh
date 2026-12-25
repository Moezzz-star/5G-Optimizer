#!/bin/bash
# usage: bash scripts/compare.sh [scenarios...]   (default: surge flash)
# Runs each scenario with: reactive (HPA), current (scaler, no model), forecast (scaler + model).
cd "$(dirname "$0")/.."
SCENARIOS=${*:-surge flash}
OUT=data/video
mkdir -p $OUT
SCALER=
PF=

stop_helpers() {
  [ -n "$SCALER" ] && kill $SCALER 2>/dev/null
  [ -n "$PF" ] && kill $PF 2>/dev/null
  SCALER= PF=
}
trap 'stop_helpers; docker rm -f loadgen >/dev/null 2>&1' EXIT
die() { echo "STOP: $*"; exit 1; }

start_forecast_api() {
  kubectl port-forward svc/forecast 8001:8000 >$OUT/portforward.log 2>&1 &
  PF=$!
  for i in $(seq 15); do
    curl -sf localhost:8001/health >/dev/null && return
    sleep 1
  done
  die "forecast API not reachable, see $OUT/portforward.log"
}

# checks before spending an hour
[ "$(docker exec nr_ue ip -o link | grep -c uesimtun)" = 10 ] || die "need 10 UE tunnels, run scripts/lab-up.sh"
NODE_IP=$(docker inspect -f '{{(index .NetworkSettings.Networks "docker_open5gs_default").IPAddress}}' k3d-lab-server-0)
[ -n "$NODE_IP" ] || die "k3d cluster is not running"
kubectl top pods -l app=app >/dev/null || die "pod metrics not ready, wait a minute"
start_forecast_api
stop_helpers

for SC in $SCENARIOS; do
  for MODE in reactive current forecast; do
    echo "== $(date +%H:%M) $SC / $MODE"
    docker rm -f loadgen >/dev/null 2>&1
    kubectl delete hpa app --ignore-not-found >/dev/null
    kubectl scale deployment app --replicas=1 >/dev/null
    sleep 45
    [ $MODE = reactive ] && kubectl apply -f k8s/hpa.yaml >/dev/null
    [ $MODE = forecast ] && start_forecast_api
    docker run -d --name loadgen --network container:nr_ue \
      -v $PWD/load/scenario.py:/scenario.py lab-exporter \
      python -u /scenario.py $NODE_IP 30080 $SC >/dev/null || die "load did not start"
    if [ $MODE != reactive ]; then
      PYTHONPATH=ml .venv/bin/python scaling/scaler.py $MODE $OUT/${SC}_${MODE}.scaler.csv \
        >$OUT/${SC}_${MODE}.scaler.log 2>&1 &
      SCALER=$!
    fi
    .venv/bin/python scripts/record.py $SC $OUT/${SC}_${MODE}.csv
    [ -n "$SCALER" ] && ! kill -0 $SCALER 2>/dev/null && echo "WARNING: the scaler crashed, see its log"
    stop_helpers
    echo "   rows recorded: $(($(wc -l < $OUT/${SC}_${MODE}.csv) - 1))"
    [ $MODE = forecast ] && echo "   forecast failures: $(grep -c 'forecast failed' $OUT/${SC}_${MODE}.scaler.log)"
  done
done
kubectl delete hpa app --ignore-not-found >/dev/null
kubectl scale deployment app --replicas=1 >/dev/null
echo "All runs done. Next: python3 scripts/video_dashboard.py"
