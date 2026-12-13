import asyncio
import logging
import sys
from pathlib import Path


def main():
    runtime_dir = Path(__file__).resolve().parent / "day5_wk1"
    sys.path.insert(0, str(runtime_dir))

    import node

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s"
    )

    try:
        asyncio.run(node.main())
    except KeyboardInterrupt:
        print("\nMeshWeaver node stopped.")


if __name__ == "__main__":
    main()
