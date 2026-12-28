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


@dataclass(frozen=True)
class OxygenSensorReading:
    """Represent a conventional oxygen-sensor OBD-II reading."""

    pid: int
    bank: int
    sensor: int
    voltage: float | None
    short_term_fuel_trim: float | None
    status: str = "available"
    raw_response: str | None = None
    error: str | None = None
    location_confirmed: bool | None = None
    presence_response: str | None = None

    @property
    def name(self) -> str:
        """Return the standard oxygen-sensor location name."""

        return f"Oxygen sensor bank {self.bank}, sensor {self.sensor}"

    @property
    def pid_hex(self) -> str:
        """Return the PID formatted as a two-character hexadecimal value."""

        return f"{self.pid:02X}"


@dataclass(frozen=True)
class ReadinessMonitor:
    """Represent the support and completion state of one OBD monitor."""

    name: str
    supported: bool
    complete: bool | None


@dataclass(frozen=True)
class ReadinessStatus:
    """Represent the OBD readiness status reported by PID 01 or PID 41."""

    mil_on: bool
    diagnostic_trouble_code_count: int
    ignition_type: str
    monitors: tuple[ReadinessMonitor, ...]


@dataclass(frozen=True)
class VehicleInformation:
    """Represent standard Mode 09 vehicle information when it is available."""

    vin: str | None
    calibration_ids: tuple[str, ...]
    calibration_verification_numbers: tuple[str, ...]


@dataclass(frozen=True)
class AdapterDiagnostics:
    """Represent adapter identity and the active vehicle communication protocol."""

    adapter_identity: str
    protocol_description: str
    protocol_number: str
