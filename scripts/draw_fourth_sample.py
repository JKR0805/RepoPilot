"""Draw the 200-task sample (decision 27): Verified tasks that no instance list or run has used."""

import re
from collections import Counter
from pathlib import Path

from repopilot.tasks.sample import read_instances, stratified_sample, write_instances
from repopilot.tasks.swebench import load_rows

LISTS = Path("instances")
FIRST = LISTS / "verified_sample50_seed20261224.txt"
OUT = LISTS / "verified_sample200_seed20261231.txt"
SEED = 20261231
# Named one by one, so that a list added later cannot change the draw.
USED = [
    "lite_dev.txt",
    "lite_dev_sanity3.txt",
    "local_one.txt",
    "local_pydicom.txt",
    "local_two.txt",
    "pilot5.txt",
    "pilot_sqlfluff.txt",
    "verified_repeat10_seed20261224.txt",
    "verified_sample50_seed20261224.txt",
    "verified_sample50b_seed20261226.txt",
    "verified_sample100_seed20261229.txt",
]


def ids_in_runs(root: Path = Path("runs")) -> set[str]:
    """Task ids that name a file or folder in the first four levels of the run folders."""
    found: set[str] = set()
    for depth in range(1, 5):
        for path in root.glob("/".join("*" * depth)):
            found |= set(re.findall(r"[a-z][\w-]*?__[a-z][\w-]*?-\d+", path.name))
    return found


if OUT.exists():
    raise SystemExit(f"{OUT} exists and is not redrawn")
meta = {k: read_instances(FIRST).require(k) for k in ("dataset", "split", "revision")}
used = {i for name in USED for i in read_instances(LISTS / name).ids}
rows = load_rows(meta["dataset"], meta["split"], meta["revision"])
fresh = [r for r in rows if r["instance_id"] not in used]
in_runs = ids_in_runs()
known = in_runs & {r["instance_id"] for r in rows}
seen = known - used
print(
    len(rows),
    "tasks,",
    len(fresh),
    "in no list;",
    len(known),
    "have a run,",
    len(seen),
    "of them in no list",
)
if len(fresh) != 300 or seen:
    raise SystemExit(f"stopped before drawing: {sorted(seen)}")
ids = stratified_sample(fresh, 200, SEED)
assert len(set(ids)) == 200 and not used & set(ids)
header = {**meta, "seed": str(SEED), "excludes": "every task in an earlier instance list"}
print(write_instances(OUT, ids, header))
by_id = {r["instance_id"]: r for r in rows}
for key in ("difficulty", "repo"):
    print(dict(Counter(by_id[i][key] for i in ids).most_common()))
