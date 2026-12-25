#!/bin/bash
# Start the whole lab, also after a reboot.
cd "$(dirname "$0")/.."
docker rm -f loadgen >/dev/null 2>&1
# stop the extras first, so they cannot take an IP address that a 5G container needs
k3d cluster stop lab
docker stop exporter detector >/dev/null 2>&1

cd ~/docker_open5gs && set -a && source .env && set +a
# start the existing containers; recreate them if Docker lost a file mount (volumes are kept)
docker compose -f sa-deploy.yaml start || docker compose -f sa-deploy.yaml up -d --force-recreate
sleep 30
docker start nr_gnb || docker compose -f nr-gnb.yaml up -d --force-recreate
sleep 10
docker restart nr_ue || docker compose -f nr-ue.yaml up -d --force-recreate
sleep 15
CFG=$(docker exec nr_ue sh -c "grep -rl $UE1_IMSI /UERANSIM --include=*.yaml | head -1")
NEXT=$(printf "%015d" $((10#$UE1_IMSI + 1)))
docker exec -d nr_ue sh -c "cd /UERANSIM/build && ./nr-ue -c $CFG -i imsi-$NEXT -n 9 > /tmp/ues.log 2>&1"
sleep 20
echo "UE tunnels: $(docker exec nr_ue grep -c uesimtun /proc/net/dev) (expected 10)"

k3d cluster start lab
docker network connect docker_open5gs_default k3d-lab-server-0 2>/dev/null
docker start exporter
docker start detector || echo "WARNING: the anomaly detector did not start"
