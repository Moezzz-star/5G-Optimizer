"""usage: python3 scripts/record.py SCENARIO OUTFILE   (records until the load ends)"""
import subprocess, sys, time

name, out = sys.argv[1], sys.argv[2]
READ = "import urllib.request as u; print(u.urlopen('http://localhost:9300').read().decode())"

def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=15).stdout

restored = []
start, killed, f = time.time(), [], open(out, "w")
f.write("timestamp,scenario,rps,max_ue_rps,active_ues,p95_ms,failed,copies,cpu_m,memory_mi,anomaly\n")
while "true" in run("docker", "inspect", "-f", "{{.State.Running}}", "loadgen"):
    t = time.time() - start
    if name == "failure":
        for at in (240, 420):          # 20 s outage, twice
            if t >= at and at not in killed:
                run("kubectl", "scale", "deployment", "app", "--replicas=0")
                run("kubectl", "delete", "pod", "-l", "app=app", "--grace-period=0", "--force")
                killed.append(at)
            if t >= at + 20 and at not in restored:
                run("kubectl", "scale", "deployment", "app", "--replicas=1")
                restored.append(at)
    text = run("docker", "exec", "loadgen", "python", "-c", READ)
    m = dict(l.rsplit(" ", 1) for l in text.splitlines() if l.startswith("lab_"))
    if "lab_requested_rps" in m:
        ue = [float(v) for k, v in m.items() if k.startswith("lab_ue_rps")]
        top = [l.split() for l in run("kubectl", "top", "pods", "-l", "app=app", "--no-headers").splitlines()]
        cpu = sum(int(x[1].rstrip("m")) for x in top)
        mem = sum(int(x[2].rstrip("Mi")) for x in top)
        copies = run("kubectl", "get", "deploy", "app", "-o", "jsonpath={.status.readyReplicas}") or 0
        injected = any(k <= t < k + 30 for k in killed)
        anomaly = 1 if injected or float(m["lab_anomaly_label"]) else 0
        f.write(f"{int(time.time())},{name},{m['lab_requested_rps']},{max(ue, default=0)},{m['lab_active_ues']},"
                f"{m['lab_p95_ms']},{m['lab_requests_total{result=\"failed\"}']},{copies},{cpu},{mem},{anomaly}\n")
        f.flush()
    time.sleep(max(0, 5 - (time.time() - start) % 5))
