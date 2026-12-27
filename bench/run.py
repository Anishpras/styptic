"""Times secret scanners on the corpus and scores them by flagged file.
Usage: run.py CORPUS NAME=PATH...   names: styptic betterleaks gitleaks trufflehog noseyparker"""
import json, os, pathlib, shutil, statistics, subprocess, sys, tempfile, time, collections

corpus = pathlib.Path(sys.argv[1]).resolve()
bins = dict(a.split("=", 1) for a in sys.argv[2:])
truth = json.loads(corpus.with_suffix(".truth.json").read_text())
tmp = pathlib.Path(tempfile.mkdtemp())
rep = tmp / "report.json"

def names(paths):
    """Maps reported paths back to corpus files, including `a.zst!inner` style archive paths."""
    seen = set()
    for p in paths:
        base = p.split(corpus.name + "/")[-1].split("!")[0].split("/")[0]
        if base in truth: seen.add(base)
        elif base + ".zst" in truth: seen.add(base + ".zst")
    return seen

def leaks_json(_):
    return [x.get("File") or x.get("file") or x.get("Attributes", {}).get("path", "") for x in json.loads(rep.read_text() or "[]")]

def better(_):
    return [x["location"]["path"] for x in json.loads(rep.read_text())["findings"]]

def hog(stdout):
    return [json.loads(l)["SourceMetadata"]["Data"]["Filesystem"]["file"] for l in stdout.splitlines() if l.startswith("{")]

def nosey(_):
    o = subprocess.run([bins["noseyparker"], "report", "-d", tmp / "np", "--format", "json"], capture_output=True, text=True).stdout
    return [p["path"] for f in json.loads(o) for m in f["matches"] for p in m["provenance"] if "path" in p]

def tools():
    c = str(corpus)
    if b := bins.get("styptic"):
        yield "styptic", [b, "--json", c], lambda o: [f for s in json.loads(o)["secrets"] for f in s["files"]]
    if b := bins.get("betterleaks"):
        yield "betterleaks", [b, c, "--no-banner", "-s", "-l", "error", "--exit-code", "0", "-o", str(rep)], better
    if b := bins.get("gitleaks"):
        base = [b, "dir", c, "--no-banner", "-l", "error", "--exit-code", "0", "-f", "json", "-r", str(rep)]
        yield "gitleaks", base, leaks_json
        yield "gitleaks, archives on", base + ["--max-archive-depth", "1"], leaks_json
    if b := bins.get("trufflehog"):
        yield "trufflehog", [b, "filesystem", c, "--no-verification", "--no-update", "--json", "--log-level=-1"], hog
    if b := bins.get("noseyparker"):
        yield "noseyparker", [b, "scan", "-q", "-d", str(tmp / "np"), c], nosey

real = {n for n, t in truth.items() if t["kind"] != "decoy"}
zst = {n for n in real if truth[n].get("zst")}
decoys = set(truth) - real
print(f"{'tool':24}{'median s':>9}{'runs':>5}{'plain':>9}{'.zst':>7}{'decoys':>8}   missed (plain files) by context")
results = {}
for name, cmd, parse in tools():
    times, out = [], None
    budget = time.time() + 12
    while len(times) < 7 and (len(times) < 2 or time.time() < budget):
        shutil.rmtree(tmp / "np", ignore_errors=True); rep.unlink(missing_ok=True)
        t = time.perf_counter()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        times.append(time.perf_counter() - t); out = r
    try: got = names(parse(out.stdout))
    except Exception as e:
        print(f"{name:24} failed: {e!r} {out.stderr[-300:]}"); continue
    miss = collections.Counter(truth[n]["context"] for n in real - zst - got)
    results[name] = {"seconds": statistics.median(times), "runs": len(times), "plain": len(got & (real - zst)), "zst": len(got & zst), "decoys": len(got & decoys), "missed_by_context": dict(miss),
        "missed_by_kind": dict(collections.Counter(truth[n]["kind"] for n in real - zst - got))}
    v = results[name]
    print(f"{name:24}{v['seconds']:9.2f}{v['runs']:5}{v['plain']:5}/{len(real - zst)}{v['zst']:4}/{len(zst)}{v['decoys']:4}/{len(decoys)}   {dict(miss)}", flush=True)
json.dump(results, open(corpus.with_suffix(".results.json"), "w"), indent=1)
shutil.rmtree(tmp)
