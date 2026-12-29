"""The reproducibility record written once per run directory."""

import os
import platform
import subprocess
from importlib.metadata import version
from pathlib import Path

from repopilot.agent import prompts
from repopilot.agent.budget import Price
from repopilot.schema import AgentConfig, Manifest
from repopilot.tasks.sample import InstanceList
from repopilot.tools.specs import tool_schema_hash


def code_commit(root: Path) -> str:
    done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else "no-commit"


def build_manifest(
    config: AgentConfig, price: Price, instances: InstanceList, instances_file: Path
) -> Manifest:
    seed = instances.meta.get("seed")
    return Manifest(
        dataset_id=instances.require("dataset"),
        dataset_revision=instances.meta.get("revision", ""),
        instances_file=str(instances_file),
        instances_sha256=instances.sha256,
        sample_seed=int(seed) if seed else None,
        harness_version=version("swebench"),
        model_id=config.model_id,
        prompt_hashes=prompts.prompt_hashes(
            Path(config.system_prompt_file), config.review_tests or config.review_by_model
        ),
        tool_schema_hash=tool_schema_hash(config.require_plan),
        config=config,
        prices={config.model_id: price.model_dump()},
        code_commit=code_commit(Path(__file__).parent),
        host={
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpus": os.cpu_count(),
            "python": platform.python_version(),
            # SWE-bench test directories are root-owned, so the image default user is kept
            "container_user": "image default",
        },
        langgraph_version=version("langgraph"),
        checkpointer_version=version("langgraph-checkpoint-sqlite"),
    )
