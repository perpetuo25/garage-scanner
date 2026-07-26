from datetime import datetime, timezone
from unittest.mock import Mock, call

import pytest

from garage_scanner.monitoring import LiveMonitor


def test_collect_once_records_selected_pid_readings_and_statistics() -> None:
    adapter = Mock()
    adapter.query_pid.side_effect = ["410C0BB8", "410C0FA0"]
    timestamps = iter(
        [
            datetime(2026, 7, 26, 12, 0, tzinfo=timezone.utc),
            datetime(2026, 7, 26, 12, 0, 1, tzinfo=timezone.utc),
        ]
    )
    monitor = LiveMonitor(
        adapter=adapter,
        pids=[0x0C],
        polling_interval=0.1,
        timestamp_factory=lambda: next(timestamps),
    )

    first_sample = monitor.collect_once()
    second_sample = monitor.collect_once()
    statistics = monitor.session.statistics[0x0C]

    assert first_sample.readings[0].value == 750
    assert second_sample.readings[0].value == 1000
    assert statistics.current == 1000
    assert statistics.previous == 750
    assert statistics.delta == 250
    assert statistics.minimum == 750
    assert statistics.maximum == 1000
    assert statistics.average == 875
    assert statistics.sample_count == 2
    assert adapter.query_pid.call_args_list == [call(0x0C), call(0x0C)]


def test_run_stops_when_requested_by_the_sample_callback() -> None:
    adapter = Mock()
    adapter.query_pid.return_value = "410D28"
    monitor = LiveMonitor(adapter=adapter, pids=[0x0D], polling_interval=0.1)
    samples = []

    def on_sample(sample: object) -> None:
        samples.append(sample)
        monitor.stop()

    monitor.run(on_sample)

    assert len(samples) == 1
    assert monitor.is_running is False
    assert monitor.session.samples == tuple(samples)


def test_monitor_rejects_an_interval_below_the_minimum() -> None:
    adapter = Mock()

    with pytest.raises(ValueError, match="at least 0.1 seconds"):
        LiveMonitor(adapter=adapter, pids=[0x0C], polling_interval=0.01)


def test_monitor_rejects_an_empty_pid_list() -> None:
    adapter = Mock()

    with pytest.raises(ValueError, match="at least one PID"):
        LiveMonitor(adapter=adapter, pids=[], polling_interval=0.1)
