"""Parsers for conventional narrowband oxygen-sensor live data."""

from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.models import OxygenSensorReading
from garage_scanner.obd.response import extract_response_data


CONVENTIONAL_OXYGEN_SENSOR_LOCATIONS: dict[int, tuple[int, int]] = {
    0x14: (1, 1),
    0x15: (1, 2),
    0x16: (1, 3),
    0x17: (1, 4),
    0x18: (2, 1),
    0x19: (2, 2),
    0x1A: (2, 3),
    0x1B: (2, 4),
}


def parse_oxygen_sensor_presence(response: str) -> list[int]:
    """Decode the two-bank sensor location bitmap from Mode 01 PID 13."""

    data = extract_response_data(response=response, service=0x01, pid=0x13)
    return [0x14 + bit for bit in range(8) if data[0] & (1 << bit)]


def parse_conventional_oxygen_sensor(
    response: str,
    pid: int,
) -> OxygenSensorReading:
    """Parse a Mode 01 PID 14-1B conventional oxygen-sensor response.

    These PIDs report sensor voltage and short-term fuel trim. Wideband
    oxygen-sensor PIDs use a different payload and are parsed separately.
    """

    try:
        bank, sensor = CONVENTIONAL_OXYGEN_SENSOR_LOCATIONS[pid]
    except KeyError as error:
        raise ValueError(
            f"PID {pid:02X} is not a conventional oxygen sensor PID."
        ) from error

    data = extract_response_data(response=response, service=0x01, pid=pid)

    if len(data) < 2:
        raise OBDResponseError(
            "The conventional oxygen sensor response must contain at least "
            "two data bytes."
        )

    return OxygenSensorReading(
        pid=pid,
        bank=bank,
        sensor=sensor,
        voltage=data[0] * 0.005,
        short_term_fuel_trim=(
            None if data[1] == 0xFF else (data[1] * 100 / 128) - 100
        ),
        raw_response=response,
    )
