"""Configuration loading and process-wide environment rules."""

import os
from pathlib import Path

import yaml
from pydantic import ValidationError

from repopilot.errors import ConfigError
from repopilot.schema import AgentConfig


def disable_langsmith() -> None:
    """Must run before LangGraph is imported: nothing may leave the machine via tracing."""
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"


def local_sandbox_allowed() -> bool:
    return os.environ.get("REPOPILOT_ALLOW_LOCAL") == "1"


def resolve_project_file(name: str, config_path: Path) -> Path:
    """Resolve a path from a config: as given, else relative to the config's project root."""
    direct = Path(name)
    if direct.exists():
        return direct
    candidate = config_path.resolve().parent.parent / name
    if candidate.exists():
        return candidate
    raise ConfigError(f"file not found: {name}")


def load_config(path: Path) -> AgentConfig:
    try:
        config = AgentConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise ConfigError(f"cannot load config {path}: {exc}") from exc
    config.system_prompt_file = str(resolve_project_file(config.system_prompt_file, path))
    config.prices_file = str(resolve_project_file(config.prices_file, path))
    return config
