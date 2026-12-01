
"""Resource monitoring utilities for MeshWeaver."""

import psutil


class ResourceMonitor:
    """Collects CPU and memory utilization of the local node."""

    def __init__(self, cpu_interval=None):
        self.cpu_interval = cpu_interval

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
            "memory_percent": self.get_memory_usage()
        }
