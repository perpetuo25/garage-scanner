from garage_scanner.monitoring.models import MonitoringSample, SensorStatistics
from garage_scanner.obd.models import SensorReading


class MonitoringSession:
    """Store monitoring samples and derive per-sensor statistics."""

    def __init__(self, pids: tuple[int, ...]) -> None:
        self._pids = pids
        self._samples: list[MonitoringSample] = []
        self._statistics: dict[int, SensorStatistics] = {}

    @property
    def samples(self) -> tuple[MonitoringSample, ...]:
        """Return the samples collected during this session."""

        return tuple(self._samples)

    @property
    def statistics(self) -> dict[int, SensorStatistics]:
        """Return the latest statistics keyed by PID."""

        return dict(self._statistics)

    def record(self, sample: MonitoringSample) -> None:
        """Record one complete polling-cycle sample."""

        sample_pids = tuple(reading.pid for reading in sample.readings)

        if sample_pids != self._pids:
            raise ValueError(
                "The monitoring sample readings do not match the selected PIDs."
            )

        self._samples.append(sample)

        for reading in sample.readings:
            self._statistics[reading.pid] = self._update_statistics(reading)

    def _update_statistics(self, reading: SensorReading) -> SensorStatistics:
        """Calculate updated statistics after recording one sensor reading."""

        previous_statistics = self._statistics.get(reading.pid)

        if previous_statistics is None:
            return SensorStatistics(
                pid=reading.pid,
                name=reading.name,
                unit=reading.unit,
                current=reading.value,
                previous=None,
                delta=None,
                minimum=reading.value,
                maximum=reading.value,
                average=float(reading.value),
                sample_count=1,
            )

        sample_count = previous_statistics.sample_count + 1
        average = (
            (previous_statistics.average * previous_statistics.sample_count)
            + reading.value
        ) / sample_count

        return SensorStatistics(
            pid=reading.pid,
            name=reading.name,
            unit=reading.unit,
            current=reading.value,
            previous=previous_statistics.current,
            delta=reading.value - previous_statistics.current,
            minimum=min(previous_statistics.minimum, reading.value),
            maximum=max(previous_statistics.maximum, reading.value),
            average=average,
            sample_count=sample_count,
        )
