"""python -m minecraft_portal: serves the portal in the mode the environment names."""

from __future__ import annotations

import os
import sys

from .app import create_app
from .config import Config, ConfigError
from .server import serve


def main() -> int:
    """Serves until stopped; 2 when a setting is wrong."""
    try:
        config = Config.from_env(os.environ)
    except ConfigError as error:
        print(f"minecraft-portal: {error}", file=sys.stderr)
        return 2
    print(f"minecraft-portal: {config.mode} on port {config.port}", flush=True)
    serve(create_app(config), config)
    return 0


if __name__ == "__main__":
    sys.exit(main())
