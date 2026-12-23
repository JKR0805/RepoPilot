"""Seeded stratified sampling and the instance list file."""

import hashlib
import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from repopilot.errors import ConfigError


def stratified_sample(
    rows: Sequence[Mapping[str, Any]], n: int, seed: int, key: str = "difficulty"
) -> list[str]:
    if not 0 < n <= len(rows):
        raise ConfigError(f"cannot sample {n} of {len(rows)} rows")
    groups: dict[str, list[str]] = {}
    for row in rows:
        groups.setdefault(str(row.get(key, "")), []).append(row["instance_id"])
    names = sorted(groups)
    shares = {g: n * len(groups[g]) / len(rows) for g in names}
    counts = {g: math.floor(shares[g]) for g in names}
    by_remainder = sorted(names, key=lambda g: (-(shares[g] - counts[g]), g))
    for name in by_remainder[: n - sum(counts.values())]:
        counts[name] += 1
    rng = random.Random(seed)
    picked: list[str] = []
    for name in names:
        picked += rng.sample(sorted(groups[name]), counts[name])
    return sorted(picked)


@dataclass(frozen=True)
class InstanceList:
    ids: list[str]
    meta: dict[str, str]
    sha256: str

    def require(self, key: str) -> str:
        if not self.meta.get(key):
            raise ConfigError(f"instance list has no '# {key}:' header")
        return self.meta[key]


def write_instances(path: Path, ids: list[str], meta: Mapping[str, str]) -> str:
    lines = [f"# {k}: {v}" for k, v in meta.items()] + ids
    data = ("\n".join(lines) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def read_instances(path: Path) -> InstanceList:
    data = path.read_bytes()
    ids: list[str] = []
    meta: dict[str, str] = {}
    for line in data.decode("utf-8").splitlines():
        if line.startswith("#"):
            key, sep, value = line[1:].partition(":")
            if sep:
                meta[key.strip()] = value.strip()
        elif line.strip():
            ids.append(line.strip())
    if not ids:
        raise ConfigError(f"no instances in {path}")
    return InstanceList(ids, meta, hashlib.sha256(data).hexdigest())
