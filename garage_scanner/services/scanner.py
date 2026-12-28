from collections.abc import Callable
from dataclasses import replace
from enum import StrEnum
from threading import RLock

from garage_scanner.elm327 import ELM327
from garage_scanner.obd.live_data import parse_live_data
from garage_scanner.obd.models import (
    AdapterDiagnostics,
    OxygenSensorReading,
    ReadinessStatus,
    SensorReading,
    VehicleInformation,
)
from garage_scanner.obd.oxygen_sensors import (
    CONVENTIONAL_OXYGEN_SENSOR_LOCATIONS,
    parse_conventional_oxygen_sensor,
    parse_oxygen_sensor_presence,
)
from garage_scanner.obd.supported_pids import parse_supported_pids
from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.exceptions import NoDataOBDResponseError
from garage_scanner.obd.readiness import (
    parse_readiness_current_drive,
    parse_readiness_since_clear,
)
from garage_scanner.obd.vehicle_info import (
    parse_calibration_identifications,
    parse_calibration_verification_numbers,
    parse_vehicle_identification_number,
)
from garage_scanner.obd.freeze_frame import (
    DEFAULT_FREEZE_FRAME_PIDS,
    parse_freeze_frame_dtc,
    parse_freeze_frame_reading,
)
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

        if self.state is ScannerState.ERROR:
            self.serial_manager.disconnect()
            self.state = ScannerState.DISCONNECTED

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

            if any(pid not in CONVENTIONAL_OXYGEN_SENSOR_LOCATIONS for pid in pids):
                raise ValueError("Only conventional oxygen sensor PIDs are allowed.")

            try:
                supported = set(parse_supported_pids(self.adapter.query_pid(0x00)))
            except NoDataOBDResponseError:
                supported = None

            present = None
            presence_response = None
            if supported is None or 0x13 in supported:
                try:
                    presence_response = self.adapter.query_pid(0x13)
                    present = set(parse_oxygen_sensor_presence(presence_response))
                except NoDataOBDResponseError:
                    pass

            readings = []
            for pid in dict.fromkeys(pids):
                bank, sensor = CONVENTIONAL_OXYGEN_SENSOR_LOCATIONS[pid]
                if supported is not None and pid not in supported:
                    readings.append(OxygenSensorReading(
                        pid, bank, sensor, None, None, status="unsupported"
                    ))
                    continue
                # Location and support bitmaps can disagree. Preserve that
                # evidence, but let the supported PID's response decide availability.
                response = self.adapter.query_pid(pid)
                try:
                    readings.append(parse_conventional_oxygen_sensor(response, pid))
                except NoDataOBDResponseError:
                    readings.append(OxygenSensorReading(
                        pid, bank, sensor, None, None,
                        status="no_data", raw_response=response,
                    ))
                except OBDResponseError as error:
                    readings.append(OxygenSensorReading(
                        pid, bank, sensor, None, None,
                        status="error", raw_response=response, error=str(error),
                    ))
            return [
                replace(
                    reading,
                    location_confirmed=(
                        reading.pid in present if present is not None else None
                    ),
                    presence_response=presence_response,
                )
                for reading in readings
            ]

    def read_readiness_status(
        self,
    ) -> tuple[ReadinessStatus, ReadinessStatus | None]:
        """Read readiness since clearing DTCs and for the current drive cycle."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            since_clear = parse_readiness_since_clear(self.adapter.query_pid(0x01))

            try:
                current_drive = parse_readiness_current_drive(
                    self.adapter.query_pid(0x41)
                )
            except NoDataOBDResponseError:
                current_drive = None

            return since_clear, current_drive

    def read_vehicle_identification_number(self) -> str | None:
        """Read the standard vehicle identification number when available."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            try:
                response = self.adapter.query_pid(0x02, service=0x09)
                return parse_vehicle_identification_number(response)
            except NoDataOBDResponseError:
                return None

    def read_adapter_diagnostics(self) -> AdapterDiagnostics:
        """Read the adapter identity and its active vehicle communication protocol."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            return AdapterDiagnostics(
                adapter_identity=self.adapter.identify(),
                protocol_description=self.adapter.describe_active_protocol(),
                protocol_number=self.adapter.get_active_protocol_number(),
            )

    def read_vehicle_information(self) -> VehicleInformation:
        """Read standard Mode 09 identity and calibration information."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            try:
                vin = parse_vehicle_identification_number(
                    self.adapter.query_pid(0x02, service=0x09)
                )
            except NoDataOBDResponseError:
                vin = None

            try:
                calibration_ids = parse_calibration_identifications(
                    self.adapter.query_pid(0x04, service=0x09)
                )
            except NoDataOBDResponseError:
                calibration_ids = ()

            try:
                calibration_verification_numbers = (
                    parse_calibration_verification_numbers(
                        self.adapter.query_pid(0x06, service=0x09)
                    )
                )
            except NoDataOBDResponseError:
                calibration_verification_numbers = ()

            return VehicleInformation(
                vin=vin,
                calibration_ids=calibration_ids,
                calibration_verification_numbers=calibration_verification_numbers,
            )

    def read_freeze_frame(
        self,
    ) -> tuple[DiagnosticTroubleCode | None, list[SensorReading]]:
        """Read the current DTC-triggered freeze frame when it is available."""

        with self._command_lock:
            if self.state is not ScannerState.READY or self.adapter is None:
                raise RuntimeError("The scanner is not ready.")

            trouble_code = parse_freeze_frame_dtc(
                self.adapter.query_pid(0x02, service=0x02)
            )

            if trouble_code is None:
                return None, []

            readings: list[SensorReading] = []

            for pid in DEFAULT_FREEZE_FRAME_PIDS:
                try:
                    reading = parse_freeze_frame_reading(
                        self.adapter.query_pid(pid, service=0x02),
                        pid,
                    )
                except NoDataOBDResponseError:
                    continue

                readings.append(reading)

            return trouble_code, readings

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
