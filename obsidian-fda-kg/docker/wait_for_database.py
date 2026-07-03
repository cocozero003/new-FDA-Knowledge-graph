import socket
import sys
import time
from urllib.parse import urlparse


def main() -> int:
    if len(sys.argv) < 2:
        return 0

    parsed = urlparse(sys.argv[1])
    if parsed.scheme.startswith("sqlite"):
        return 0

    host = parsed.hostname
    port = parsed.port or 5432
    if not host:
        return 0

    deadline = time.time() + 60
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=3):
                print(f"Database is reachable at {host}:{port}")
                return 0
        except OSError:
            print(f"Waiting for database at {host}:{port}...")
            time.sleep(2)

    print(f"Timed out waiting for database at {host}:{port}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
