from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from threading import Event
from time import monotonic

from garage_scanner.elm327 import ELM327
from garage_scanner.monitoring.models import MonitoringSample
from garage_scanner.monitoring.session import MonitoringSession
from garage_scanner.obd.live_data import parse_live_data


MINIMUM_POLLING_INTERVAL = 0.1


class LiveMonitor:
    """Poll selected live-data PIDs until the monitoring session is stopped."""

    def __init__(
        self,
        adapter: ELM327,
        pids: Iterable[int],
        polling_interval: float,
        timestamp_factory: Callable[[], datetime] | None = None,
    ) -> None:
        selected_pids = tuple(pids)

        if not selected_pids:
            raise ValueError("Monitoring requires at least one PID.")

        if len(selected_pids) != len(set(selected_pids)):
            raise ValueError("Monitoring PIDs must not contain duplicates.")

        if polling_interval < MINIMUM_POLLING_INTERVAL:
            raise ValueError(
                "The polling interval must be at least 0.1 seconds."
            )

        self.adapter = adapter
        self.pids = selected_pids
        self.polling_interval = polling_interval
        self.timestamp_factory = timestamp_factory or _utc_now
        self.session = MonitoringSession(selected_pids)
        self._stop_event = Event()
        self._is_running = False

    @property
    def is_running(self) -> bool:
        """Return whether the polling loop is currently active."""

        return self._is_running

    def collect_once(self) -> MonitoringSample:
        """Query every selected PID and record one timestamped sample."""

        readings = tuple(
            parse_live_data(self.adapter.query_pid(pid), pid)
            for pid in self.pids
        )
        sample = MonitoringSample(
            timestamp=self.timestamp_factory(),
            readings=readings,
        )
        self.session.record(sample)

        return sample

    def run(self, on_sample: Callable[[MonitoringSample], None]) -> None:
        """Run the polling loop until ``stop`` is called from another context."""

        if self._is_running:
            raise RuntimeError("The monitoring session is already running.")

        self._stop_event.clear()
        self._is_running = True

        try:
            while not self._stop_event.is_set():
                cycle_started = monotonic()
                on_sample(self.collect_once())
                remaining_interval = self.polling_interval - (
                    monotonic() - cycle_started
                )

                if remaining_interval > 0:
                    self._stop_event.wait(remaining_interval)
        finally:
            self._is_running = False

    def stop(self) -> None:
        """Request that a running polling loop stop after the current query cycle."""

        self._stop_event.set()


def _utc_now() -> datetime:
    """Return the current UTC timestamp for a monitoring sample."""

    return datetime.now(timezone.utc)
