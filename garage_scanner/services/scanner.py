from collections.abc import Callable
from enum import StrEnum
from threading import RLock

from garage_scanner.elm327 import ELM327
from garage_scanner.obd.live_data import parse_live_data
from garage_scanner.obd.models import OxygenSensorReading, SensorReading
from garage_scanner.obd.oxygen_sensors import parse_conventional_oxygen_sensor
from garage_scanner.obd.dtc import (
    DiagnosticTroubleCode, parse_pending_dtc_response,
    parse_permanent_dtc_response, parse_stored_dtc_response,
    validate_clear_dtc_response,
)
from garage_scanner.serial_manager import SerialDevice, SerialManager


class ScannerState(StrEnum):
    """Represent the lifecycle state of the local diagnostic scanner."""

    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    INITIALIZING = "initializing"
    READY = "ready"
    ERROR = "error"


class ScannerService:
    """Coordinate adapter connection and initialization for application layers."""

    def __init__(
        self,
        serial_manager: SerialManager | None = None,
        adapter_factory: Callable[[SerialManager], ELM327] = ELM327,
    ) -> None:
        self.serial_manager = serial_manager or SerialManager()
        self.adapter_factory = adapter_factory
        self.adapter: ELM327 | None = None
        self.state = ScannerState.DISCONNECTED
        self._command_lock = RLock()

    def list_devices(self) -> list[SerialDevice]:
        """Return serial devices visible to the operating system."""

        return self.serial_manager.list_devices()

    def connect(self) -> None:
        """Connect the supported adapter and apply its standard configuration."""

        if self.state is not ScannerState.DISCONNECTED:
            raise RuntimeError(f"The scanner is currently {self.state.value}.")

        try:
            self.state = ScannerState.CONNECTING
            device = self.serial_manager.find_supported_device()
            self.serial_manager.connect(device)
            self.adapter = self.adapter_factory(self.serial_manager)
            self.state = ScannerState.INITIALIZING
            self.adapter.initialize()
        except Exception:
            self.adapter = None
            self.serial_manager.disconnect()
            self.state = ScannerState.ERROR
            raise

        self.state = ScannerState.READY

    def disconnect(self) -> None:
        """Close the active adapter connection and reset service state."""

        self.serial_manager.disconnect()
        self.adapter = None
        self.state = ScannerState.DISCONNECTED

    def read_live_data(self, pids: list[int]) -> list[SensorReading]:
        """Query and decode the selected Mode 01 live-data PIDs."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            return [
                parse_live_data(self.adapter.query_pid(pid), pid)
                for pid in pids
            ]

    def read_conventional_oxygen_sensors(
        self,
        pids: list[int],
    ) -> list[OxygenSensorReading]:
        """Query selected conventional oxygen-sensor PIDs."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            return [
                parse_conventional_oxygen_sensor(self.adapter.query_pid(pid), pid)
                for pid in pids
            ]

    def read_diagnostic_trouble_codes(self) -> dict[str, list[DiagnosticTroubleCode]]:
        """Read stored, pending, and permanent DTCs from the ready adapter."""
        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")
            return {
                "stored": parse_stored_dtc_response(self.adapter.query_service(0x03)),
                "pending": parse_pending_dtc_response(self.adapter.query_service(0x07)),
                "permanent": parse_permanent_dtc_response(self.adapter.query_service(0x0A)),
            }

    def clear_diagnostic_trouble_codes(self) -> None:
        """Clear stored and pending DTCs after the API confirms user intent."""
        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")
            validate_clear_dtc_response(self.adapter.query_service(0x04))
