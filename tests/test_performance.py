"""Automated tests for performance benchmarking."""

import unittest

from unittest.mock import AsyncMock

from meshweaver.performance import (
    calculate_statistics,
    run_benchmark,
)


class PerformanceStatisticsTests(unittest.TestCase):

    def test_successful_statistics(self):
        result = calculate_statistics(
            [0.01, 0.02, 0.03],
            1.0,
            3,
        )

        self.assertEqual(result["successful"], 3)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["success_rate"], 100)

    def test_throughput(self):
        result = calculate_statistics(
            [0.01] * 10,
            2.0,
            10,
        )

        self.assertEqual(result["throughput"], 5)

    def test_average_latency(self):
        result = calculate_statistics(
            [0.01, 0.02, 0.03],
            1.0,
            3,
        )

        self.assertAlmostEqual(
            result["average_latency_ms"],
            20.0,
        )

    def test_median_latency(self):
        result = calculate_statistics(
            [0.01, 0.02, 0.03],
            1.0,
            3,
        )

        self.assertAlmostEqual(
            result["median_latency_ms"],
            20.0,
        )

    def test_p95_latency(self):
        result = calculate_statistics(
            [number / 1000 for number in range(1, 101)],
            1.0,
            100,
        )

        self.assertAlmostEqual(
            result["p95_latency_ms"],
            95.0,
        )

    def test_partial_failure(self):
        result = calculate_statistics(
            [0.01, 0.02],
            1.0,
            4,
        )

        self.assertEqual(result["failed"], 2)
        self.assertEqual(result["success_rate"], 50)

    def test_all_failed(self):
        result = calculate_statistics(
            [],
            1.0,
            5,
        )

        self.assertEqual(result["successful"], 0)
        self.assertEqual(result["failed"], 5)
        self.assertEqual(result["throughput"], 0)

    def test_invalid_elapsed(self):
        for elapsed in (
            0, -1, float("inf"), float("nan")
        ):
            with self.subTest(elapsed=elapsed):
                with self.assertRaises(ValueError):
                    calculate_statistics(
                        [0.01],
                        elapsed,
                        1,
                    )


class BenchmarkExecutionTests(
    unittest.IsolatedAsyncioTestCase
):

    async def test_successful_benchmark(self):
        pool = AsyncMock()

        async def execute(function, number, **kwargs):
            return number * number

        pool.submit.side_effect = execute

        result = await run_benchmark(
            pool,
            total_tasks=20,
            concurrency=4,
        )

        self.assertEqual(result["successful"], 20)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(pool.submit.call_count, 20)

    async def test_failure_reporting(self):
        pool = AsyncMock()

        async def execute(function, number, **kwargs):
            if number == 3:
                raise RuntimeError("Intentional failure")

            return number * number

        pool.submit.side_effect = execute

        result = await run_benchmark(
            pool,
            total_tasks=5,
            concurrency=2,
        )

        self.assertEqual(result["successful"], 4)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(len(result["errors"]), 1)

        self.assertEqual(
            result["errors"][0]["task"],
            3,
        )


if __name__ == "__main__":
    unittest.main()
