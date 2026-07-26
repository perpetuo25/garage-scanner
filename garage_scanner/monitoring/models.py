from dataclasses import dataclass
from datetime import datetime

from garage_scanner.obd.models import SensorReading


@dataclass(frozen=True)
class MonitoringSample:
    """Represent all selected live-data readings from one polling cycle."""

    timestamp: datetime
    readings: tuple[SensorReading, ...]


@dataclass(frozen=True)
class SensorStatistics:
    """Represent cumulative statistics for one monitored sensor."""

    pid: int
    name: str
    unit: str
    current: int | float
    previous: int | float | None
    delta: int | float | None
    minimum: int | float
    maximum: int | float
    average: float
    sample_count: int
