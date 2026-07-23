from collections.abc import Callable
from dataclasses import dataclass


PIDDecoder = Callable[[bytes], int | float]


@dataclass(frozen=True)
class PIDDefinition:
    """Describe a standard Mode 01 OBD-II parameter identifier."""

    pid: int
    name: str
    unit: str
    byte_count: int
    decoder: PIDDecoder


def decode_engine_load(data: bytes) -> float:
    """Decode calculated engine load as a percentage."""

    return data[0] * 100 / 255


def decode_temperature(data: bytes) -> int:
    """Decode a one-byte OBD-II temperature value in Celsius."""

    return data[0] - 40


def decode_engine_rpm(data: bytes) -> float:
    """Decode engine speed in revolutions per minute."""

    return ((data[0] * 256) + data[1]) / 4


def decode_vehicle_speed(data: bytes) -> int:
    """Decode vehicle speed in kilometers per hour."""

    return data[0]


def decode_mass_air_flow(data: bytes) -> float:
    """Decode mass air flow in grams per second."""

    return ((data[0] * 256) + data[1]) / 100


def decode_throttle_position(data: bytes) -> float:
    """Decode absolute throttle position as a percentage."""

    return data[0] * 100 / 255


PID_DEFINITIONS: dict[int, PIDDefinition] = {
    0x04: PIDDefinition(
        pid=0x04,
        name="Calculated engine load",
        unit="%",
        byte_count=1,
        decoder=decode_engine_load,
    ),
    0x05: PIDDefinition(
        pid=0x05,
        name="Engine coolant temperature",
        unit="°C",
        byte_count=1,
        decoder=decode_temperature,
    ),
    0x0C: PIDDefinition(
        pid=0x0C,
        name="Engine speed",
        unit="rpm",
        byte_count=2,
        decoder=decode_engine_rpm,
    ),
    0x0D: PIDDefinition(
        pid=0x0D,
        name="Vehicle speed",
        unit="km/h",
        byte_count=1,
        decoder=decode_vehicle_speed,
    ),
    0x0F: PIDDefinition(
        pid=0x0F,
        name="Intake air temperature",
        unit="°C",
        byte_count=1,
        decoder=decode_temperature,
    ),
    0x10: PIDDefinition(
        pid=0x10,
        name="Mass air flow rate",
        unit="g/s",
        byte_count=2,
        decoder=decode_mass_air_flow,
    ),
    0x11: PIDDefinition(
        pid=0x11,
        name="Absolute throttle position",
        unit="%",
        byte_count=1,
        decoder=decode_throttle_position,
    ),
}


def get_pid_definition(pid: int) -> PIDDefinition:
    """Return the definition for a supported live data PID."""

    try:
        return PID_DEFINITIONS[pid]
    except KeyError as error:
        raise KeyError(
            f"PID {pid:02X} is not defined in the live data catalog."
        ) from error
