#!/bin/bash
# usage: ./experiment.sh reactive|current|forecast SEED MINUTES
MODE=$1
OUT=data/experiments/${MODE}_seed$2
mkdir -p $OUT
docker rm -f loadgen >/dev/null 2>&1
kubectl delete hpa app --ignore-not-found
kubectl scale deployment app --replicas=1
sleep 30
[ $MODE = reactive ] && kubectl apply -f k8s/hpa.yaml
[ $MODE = fixed2 ] && kubectl scale deployment app --replicas=2 && sleep 30
NODE_IP=$(docker inspect -f '{{(index .NetworkSettings.Networks "docker_open5gs_default").IPAddress}}' k3d-lab-server-0)
docker run -d --name loadgen --network container:nr_ue \
  -v $PWD/load/load.py:/load.py lab-exporter python -u /load.py $NODE_IP 30080 $2
SCALER=
if [ $MODE = current ] || [ $MODE = forecast ]; then
  PYTHONPATH=ml .venv/bin/python scaling/scaler.py $MODE $OUT/scaler.csv > $OUT/scaler.log 2>&1 &
  SCALER=$!
fi
echo "timestamp,ready_replicas,cpu_millicores" > $OUT/cluster.csv
END=$(($(date +%s) + $3 * 60))
while [ $(date +%s) -lt $END ]; do
  R=$(kubectl get deploy app -o jsonpath='{.status.readyReplicas}')
  C=$(kubectl top pods -l app=app --no-headers 2>/dev/null | awk '{sub("m","",$2); s+=$2} END {print s}')
  echo "$(date +%s),$R,$C" >> $OUT/cluster.csv
  sleep 5
done
[ -n "$SCALER" ] && kill $SCALER
docker logs loadgen > $OUT/loadgen.log
docker rm -f loadgen
echo "Done: $OUT"
