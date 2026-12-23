import glob
import json
import os

path = glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "NEXUS", "canary", "archive", "*", "data", "runs", "canary_16031734105.json"))[0]
d = json.load(open(path, encoding="utf-8"))


def size(x):
    return len(json.dumps(x, default=str))


print({k: size(v) for k, v in sorted(d.items(), key=lambda kv: -size(kv[1]))[:6]})
lf = d["log_findings"]
print("log_findings:", {k: size(v) for k, v in sorted(lf.items(), key=lambda kv: -size(kv[1]))[:6]})
dec = lf["decoded"]
print("decoded:", {k: size(v) for k, v in sorted(dec.items(), key=lambda kv: -size(kv[1]))[:6]})
print("target:", {k: size(v) for k, v in sorted(d["target"].items(), key=lambda kv: -size(kv[1]))[:4]})
