
from unittest.mock import patch

from meshweaver.resources import ResourceMonitor


def test_cpu_usage():
    monitor = ResourceMonitor()

    with patch("meshweaver.resources.psutil.cpu_percent", return_value=35.5):
        assert monitor.get_cpu_usage() == 35.5


def test_memory_usage():
    monitor = ResourceMonitor()

    with patch(
        "meshweaver.resources.psutil.virtual_memory"
    ) as mock_memory:
        mock_memory.return_value.percent = 60.0

        assert monitor.get_memory_usage() == 60.0


def test_resource_usage():
    monitor = ResourceMonitor()

    with patch.object(monitor, "get_cpu_usage", return_value=25.0):
        with patch.object(monitor, "get_memory_usage", return_value=45.0):
            result = monitor.get_resource_usage()

    assert result == {
        "cpu_percent": 25.0,
        "memory_percent": 45.0
    }
