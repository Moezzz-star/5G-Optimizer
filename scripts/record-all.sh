#!/bin/bash
mkdir -p data/scenarios
kubectl apply -f k8s/hpa.yaml
NODE_IP=$(docker inspect -f '{{(index .NetworkSettings.Networks "docker_open5gs_default").IPAddress}}' k3d-lab-server-0)
for S in ${@:-normal surge flash flood failure}; do
  LOAD=$S; [ $S = failure ] && LOAD=normal
  docker rm -f loadgen >/dev/null 2>&1
  kubectl scale deployment app --replicas=1; sleep 45
  docker run -d --name loadgen --network container:nr_ue \
    -v $PWD/load/scenario.py:/scenario.py lab-exporter python -u /scenario.py $NODE_IP 30080 $LOAD >/dev/null
  sleep 5
  echo "recording $S ..."
  python3 scripts/record.py $S data/scenarios/$S.csv
done
docker rm -f loadgen
wc -l data/scenarios/*.csv
