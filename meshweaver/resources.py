"""Resource monitoring utilities for MeshWeaver."""
import os
import time
import psutil


class ResourceMonitor:
    """Collects CPU and memory utilization of the local node."""

    def __init__(self, cpu_interval=None):
        self.cpu_interval = cpu_interval
        self._started_at = time.time()

    def get_cpu_usage(self):
        """Return CPU utilization as a percentage."""
        return psutil.cpu_percent(interval=self.cpu_interval)

    def get_memory_usage(self):
        """Return RAM utilization as a percentage."""
        return psutil.virtual_memory().percent

    def get_resource_usage(self):
        """Return a snapshot of CPU and RAM utilization."""
        return {
            "cpu_percent": self.get_cpu_usage(),
            "memory_percent": self.get_memory_usage(),
        }

    def get_detailed_metrics(self):
        """Return extended host and process metrics for monitoring dashboards."""
        vm = psutil.virtual_memory()
        proc_rss_mb = None
        try:
            proc_rss_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)
        except (psutil.Error, OSError):
            pass
        return {
            "cpu_percent": self.get_cpu_usage(),
            "memory_percent": vm.percent,
            "cpu_count": psutil.cpu_count(logical=True) or 1,
            "memory_total_mb": round(vm.total / (1024 * 1024), 1),
            "memory_available_mb": round(vm.available / (1024 * 1024), 1),
            "process_rss_mb": proc_rss_mb,
            "uptime_seconds": round(time.time() - self._started_at, 2),
        }
