import glob, re
print(f"{'experiment':22s} {'failed':>7s} {'slow 10s':>9s} {'avg copies':>10s}")
for d in sorted(glob.glob("data/experiments/*/")):
    rows = re.findall(r"p95=(\d+)ms ok=(\d+) errors=(\d+)", open(d + "loadgen.log").read())
    r = [int(l.split(",")[1]) for l in open(d + "cluster.csv").read().split()[1:] if l.split(",")[1]]
    print(f"{d.split('/')[-2]:22s} {sum(int(x[2]) for x in rows):7d} {sum(int(x[0]) > 100 for x in rows):9d} {sum(r) / len(r):10.2f}")
