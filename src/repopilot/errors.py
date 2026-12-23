"""Exception types shared across the package."""


class RepoPilotError(Exception):
    pass


class ConfigError(RepoPilotError):
    pass


class SandboxError(RepoPilotError):
    """The sandbox itself failed (not a command that exited non-zero)."""


class ModelError(RepoPilotError):
    pass


class GuardError(RepoPilotError):
    """A tool call was refused. `code` is the stable rejection reason."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
