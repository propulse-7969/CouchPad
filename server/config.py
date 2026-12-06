"""Runtime settings loaded from optional config.json."""
import json
import logging
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .pairing import CODE_PATTERN


class SettingsError(ValueError):
    """config.json exists but can't be used; the message tells the user how to fix it."""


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
        """Defaults, overridden by config.json if present.

        Settings this version doesn't know (written by a newer or older CouchPad) are ignored and
        logged rather than stopping CouchPad from starting.
        """
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError) as error:
            raise SettingsError(f"{path} isn't valid JSON ({error}).\n\nFix it, or delete it to use the defaults.") from error
        if not isinstance(data, dict):
            raise SettingsError(f'{path} must contain a JSON object, like {{"port": 8765}}.\n\nFix it, or delete it to use the defaults.')
        unknown = sorted(set(data) - set(cls.model_fields))
        if unknown:
            logging.warning('Ignoring settings this version of CouchPad does not use in %s: %s', path, ', '.join(unknown))
        try:
            return cls(**{key: value for key, value in data.items() if key in cls.model_fields})
        except ValidationError as error:
            problems = '\n'.join(f"  {'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors())
            raise SettingsError(f'{path} has a setting CouchPad can\'t use:\n{problems}\n\n'
                                'Fix it, or delete the file to use the defaults.') from error
