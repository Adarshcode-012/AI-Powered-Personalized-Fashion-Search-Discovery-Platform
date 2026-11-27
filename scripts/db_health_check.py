import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.db import health_check  # noqa: E402


def main():
    result = health_check()
    print("Database health check")
    print("-" * 40)
    for k, v in result.items():
        print(f"{k}: {v}")

    if not result["connected"] or not result["pgvector_installed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
