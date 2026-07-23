from dataclasses import dataclass


@dataclass(frozen=True)
class SensorReading:
    """Represent a decoded OBD-II live data reading."""

    pid: int
    name: str
    value: int | float
    unit: str

    @property
    def pid_hex(self) -> str:
        """Return the PID formatted as a two-character hexadecimal value."""

        return f"{self.pid:02X}"
