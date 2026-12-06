"""Runtime settings loaded from optional config.json."""
import json
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field
from .pairing import CODE_PATTERN

class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    port: int = Field(default=8765, ge=1, le=65535)
    token: str | None = Field(default=None, pattern=CODE_PATTERN)  # fixed 6-character code; default: new each launch
    deadzone: float = Field(default=.08, ge=0, lt=1)
    timeout: float = Field(default=.5, ge=.1, le=2)
    mouse_sensitivity: float = Field(default=1, gt=0, le=10)
    mouse_acceleration: float = Field(default=.01, ge=0, le=1)
    allow_takeover: bool = False
    # Install updates by themselves once no phone has been connected for a minute (required updates always do).
    auto_update: bool = True
    # Where to look for latest.json; only for testing a release before publishing it.
    update_url: str | None = Field(default=None, pattern=r'^https?://')

    @classmethod
    def load(cls, path: Path = Path('config.json')) -> 'Settings':
        """Load defaults or validate the supplied configuration."""
        return cls(**json.loads(path.read_text())) if path.exists() else cls()
