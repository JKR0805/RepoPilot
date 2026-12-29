"""Draw the second 50-task sample (decision 21): Verified tasks that no instance list has used."""

from pathlib import Path

from repopilot.tasks.sample import read_instances, stratified_sample, write_instances
from repopilot.tasks.swebench import load_rows

FIRST = Path("instances/verified_sample50_seed20261224.txt")
OUT = Path("instances/verified_sample50b_seed20261226.txt")
SEED = 20261226
LATER = Path("instances/verified_sample100_seed20261229.txt")  # drawn after this one
LISTS = sorted(Path("instances").glob("*.txt"))

meta = {k: read_instances(FIRST).require(k) for k in ("dataset", "split", "revision")}
used = {i for p in LISTS if p not in (OUT, LATER) for i in read_instances(p).ids}
rows = load_rows(meta["dataset"], meta["split"], meta["revision"])
fresh = [r for r in rows if r["instance_id"] not in used]
ids = stratified_sample(fresh, 50, SEED)
assert len(ids) == 50 and not used & set(ids)
header = {**meta, "seed": str(SEED), "excludes": "every task in the other instance lists"}
print(len(rows), len(fresh), write_instances(OUT, ids, header))
