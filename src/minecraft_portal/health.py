"""python -m minecraft_portal.health: the container's health check (GET /healthz)."""

from __future__ import annotations

import os
import sys
import urllib.request


def main() -> int:
    """0 when the portal answers its health check, 1 otherwise."""
    port = os.environ.get("PORT", "8080")
    try:
        # No proxy from the environment: the check is the container's own.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{int(port)}/healthz", timeout=5) as response:
            return 0 if response.status == 200 else 1
    except OSError, ValueError:
        return 1


if __name__ == "__main__":
    sys.exit(main())
