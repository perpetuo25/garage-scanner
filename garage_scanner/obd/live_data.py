from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.models import SensorReading
from garage_scanner.obd.pids import get_pid_definition
from garage_scanner.obd.response import extract_response_data


def parse_live_data(response: str, pid: int) -> SensorReading:
    """Parse a standard Mode 01 live data response."""

    return _parse_sensor_reading(response=response, pid=pid, service=0x01)


def _parse_sensor_reading(response: str, pid: int, service: int) -> SensorReading:
    """Parse a sensor reading returned by an OBD-II service."""

    definition = get_pid_definition(pid)

    data = extract_response_data(
        response=response,
        service=service,
        pid=pid,
    )

    if len(data) < definition.byte_count:
        raise OBDResponseError(
            f"PID {pid:02X} requires {definition.byte_count} data bytes, "
            f"but the response contains {len(data)}."
        )

    relevant_data = data[:definition.byte_count]
    value = definition.decoder(relevant_data)

    return SensorReading(
        pid=definition.pid,
        name=definition.name,
        value=value,
        unit=definition.unit,
    )
