"""usage: python scripts/plot.py SEED  ->  docs/comparison_seedN.png"""
import os, re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

seed = sys.argv[1] if len(sys.argv) > 1 else "42"
NAMES = {"reactive": "HPA (no model)", "fixed2": "2 fixed copies",
         "current": "Fast scaler (no model)", "forecast": "Fast scaler + model"}
runs = {}
for mode, name in NAMES.items():
    d = f"data/experiments/{mode}_seed{seed}/"
    if not os.path.exists(d + "loadgen.log"):
        continue
    log = [tuple(map(int, m)) for m in re.findall(
        r"t=(\d+) rate=(\d+)/s p95=(\d+)ms ok=\d+ errors=(\d+)", open(d + "loadgen.log").read())]
    rows = [l.split(",") for l in open(d + "cluster.csv").read().split()[1:]]
    pods = [(int(r[0]), int(r[1])) for r in rows if r[1]]
    runs[name] = (log, pods)
assert runs, f"no experiment found for seed {seed}"

fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)
titles = ["Requested rate (req/s)", "p95 response time (ms, log scale)", "Failed requests (total)", "Copies of the app"]
for ax, title in zip(axes, titles):
    ax.set_title(title)
    ax.grid(alpha=0.3)
for i, (name, (log, pods)) in enumerate(runs.items()):
    t0 = log[0][0]
    x = [(r[0] - t0) / 60 for r in log]
    if i == 0:
        axes[0].plot(x, [r[1] for r in log], color="gray", lw=1)
    axes[1].plot(x, [r[2] for r in log], label=name, lw=1)
    total, failed = 0, []
    for r in log:
        total += r[3]
        failed.append(total)
    axes[2].plot(x, failed, label=f"{name}: {total}")
    axes[3].step([(t - t0) / 60 for t, _ in pods], [n for _, n in pods], where="post", label=name, lw=1.2)
axes[1].set_yscale("log")
for ax in axes[1:]:
    ax.legend(loc="upper left")
axes[3].set_xlabel("minutes")
os.makedirs("docs", exist_ok=True)
plt.tight_layout()
plt.savefig(f"docs/comparison_seed{seed}.png", dpi=120)
print(f"saved docs/comparison_seed{seed}.png with {len(runs)} strategies")
