import time
import docker
from prometheus_client import start_http_server
from prometheus_client.core import REGISTRY, CounterMetricFamily, GaugeMetricFamily

client = docker.from_env()

class DockerCollector:
    def collect(self):
        cpu = CounterMetricFamily("lab_cpu_seconds", "CPU time used", labels=["name"])
        mem = GaugeMetricFamily("lab_memory_bytes", "Memory used", labels=["name"])
        rx = CounterMetricFamily("lab_rx_bytes", "Network bytes received", labels=["name"])
        tx = CounterMetricFamily("lab_tx_bytes", "Network bytes sent", labels=["name"])
        for c in client.containers.list():
            try:
                s = c.stats(stream=False, one_shot=True)
                m = s["memory_stats"]
                cpu.add_metric([c.name], s["cpu_stats"]["cpu_usage"]["total_usage"] / 1e9)
                mem.add_metric([c.name], m["usage"] - m.get("stats", {}).get("inactive_file", 0))
                nets = s.get("networks", {}).values()
                rx.add_metric([c.name], sum(n["rx_bytes"] for n in nets))
                tx.add_metric([c.name], sum(n["tx_bytes"] for n in nets))
            except Exception as e:
                print(c.name, e, flush=True)
        yield from (cpu, mem, rx, tx)

REGISTRY.register(DockerCollector())
start_http_server(9200)
while True:
    time.sleep(60)
