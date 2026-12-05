import asyncio
import json

from network_stress_test import NetworkStressTest


async def main():
    nodes = [
        ("127.0.0.1", port)
        for port in range(8001, 8011)
    ]

    tester = NetworkStressTest(
        nodes,
        requests_per_node=100,
        max_concurrency=50,
        timeout=5
    )

    results = await tester.run()

    print("\n===== MESHWEAVER NETWORK STRESS TEST =====")
    print(json.dumps(results, indent=4))


if __name__ == "__main__":
    asyncio.run(main())