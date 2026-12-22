#!/bin/bash
# usage: ./experiment.sh NAME SEED MINUTES
OUT=data/experiments/$1
mkdir -p $OUT
docker rm -f loadgen >/dev/null 2>&1
sleep 330   # let the HPA settle
kubectl get deploy app
NODE_IP=$(docker inspect -f '{{(index .NetworkSettings.Networks "docker_open5gs_default").IPAddress}}' k3d-lab-server-0)
docker run -d --name loadgen --network container:nr_ue \
  -v $PWD/load.py:/load.py lab-exporter python -u /load.py $NODE_IP 30080 $2
echo "timestamp,ready_replicas,cpu_millicores" > $OUT/cluster.csv
END=$(($(date +%s) + $3 * 60))
while [ $(date +%s) -lt $END ]; do
  R=$(kubectl get deploy app -o jsonpath='{.status.readyReplicas}')
  C=$(kubectl top pods -l app=app --no-headers 2>/dev/null | awk '{sub("m","",$2); s+=$2} END {print s}')
  echo "$(date +%s),$R,$C" >> $OUT/cluster.csv
  sleep 5
done
docker logs loadgen > $OUT/loadgen.log
docker rm -f loadgen
echo "Done: $OUT"
