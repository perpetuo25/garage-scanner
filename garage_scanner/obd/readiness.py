from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.models import ReadinessMonitor, ReadinessStatus
from garage_scanner.obd.response import extract_response_data


READINESS_SINCE_CLEAR_PID = 0x01
READINESS_CURRENT_DRIVE_PID = 0x41

CONTINUOUS_MONITORS = (
    ("Misfire", 0),
    ("Fuel system", 1),
    ("Comprehensive components", 2),
)

SPARK_IGNITION_MONITORS = (
    ("Catalyst", 0),
    ("Heated catalyst", 1),
    ("Evaporative system", 2),
    ("Secondary air system", 3),
    ("A/C refrigerant", 4),
    ("Oxygen sensor", 5),
    ("Oxygen sensor heater", 6),
    ("EGR/VVT system", 7),
)

COMPRESSION_IGNITION_MONITORS = (
    ("NMHC catalyst", 0),
    ("NOx/SCR aftertreatment", 1),
    ("Boost pressure", 3),
    ("Exhaust gas sensor", 5),
    ("Particulate matter filter", 6),
    ("EGR/VVT system", 7),
)


def parse_readiness_since_clear(response: str) -> ReadinessStatus:
    """Parse Mode 01 PID 01 readiness status since DTCs were cleared."""

    return _parse_readiness_status(response, READINESS_SINCE_CLEAR_PID)


def parse_readiness_current_drive(response: str) -> ReadinessStatus:
    """Parse Mode 01 PID 41 readiness status for the current drive cycle."""

    return _parse_readiness_status(response, READINESS_CURRENT_DRIVE_PID)


def _parse_readiness_status(response: str, pid: int) -> ReadinessStatus:
    """Parse the four status bytes returned by a readiness PID."""

    data = extract_response_data(response=response, service=0x01, pid=pid)

    if len(data) < 4:
        raise OBDResponseError(
            f"Readiness PID {pid:02X} requires four data bytes, "
            f"but the response contains {len(data)}."
        )

    status_byte, monitor_byte, support_byte, incomplete_byte = data[:4]
    is_compression_ignition = bool(monitor_byte & (1 << 3))
    monitor_definitions = (
        COMPRESSION_IGNITION_MONITORS
        if is_compression_ignition
        else SPARK_IGNITION_MONITORS
    )

    monitors = tuple(
        _build_monitor(name, bit, monitor_byte, monitor_byte, incomplete_offset=4)
        for name, bit in CONTINUOUS_MONITORS
    ) + tuple(
        _build_monitor(name, bit, support_byte, incomplete_byte)
        for name, bit in monitor_definitions
    )

    return ReadinessStatus(
        mil_on=bool(status_byte & (1 << 7)),
        diagnostic_trouble_code_count=status_byte & 0x7F,
        ignition_type=(
            "compression" if is_compression_ignition else "spark"
        ),
        monitors=monitors,
    )


def _build_monitor(
    name: str,
    bit: int,
    support_byte: int,
    incomplete_byte: int,
    incomplete_offset: int = 0,
) -> ReadinessMonitor:
    """Build a monitor state from its support and incomplete bits."""

    supported = bool(support_byte & (1 << bit))

    if not supported:
        return ReadinessMonitor(name=name, supported=False, complete=None)

    incomplete = bool(incomplete_byte & (1 << (bit + incomplete_offset)))

    return ReadinessMonitor(name=name, supported=True, complete=not incomplete)
