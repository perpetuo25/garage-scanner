import pytest

from garage_scanner.obd import OBDResponseError, parse_live_data


def test_parse_engine_load() -> None:
    """Decode calculated engine load."""

    reading = parse_live_data("410480", pid=0x04)

    assert reading.pid == 0x04
    assert reading.name == "Calculated engine load"
    assert reading.value == pytest.approx(50.196, rel=0.001)
    assert reading.unit == "%"


def test_parse_coolant_temperature() -> None:
    """Decode engine coolant temperature."""

    reading = parse_live_data("41057F", pid=0x05)

    assert reading.value == 87
    assert reading.unit == "°C"


def test_parse_engine_rpm() -> None:
    """Decode engine speed."""

    reading = parse_live_data("410C0BB8", pid=0x0C)

    assert reading.value == 750
    assert reading.unit == "rpm"


def test_parse_vehicle_speed() -> None:
    """Decode vehicle speed."""

    reading = parse_live_data("410D28", pid=0x0D)

    assert reading.value == 40
    assert reading.unit == "km/h"


def test_parse_intake_air_temperature() -> None:
    """Decode intake air temperature."""

    reading = parse_live_data("410F00", pid=0x0F)

    assert reading.value == -40
    assert reading.unit == "°C"


def test_parse_mass_air_flow() -> None:
    """Decode mass air flow rate."""

    reading = parse_live_data("411001F4", pid=0x10)

    assert reading.value == 5
    assert reading.unit == "g/s"


def test_parse_throttle_position() -> None:
    """Decode absolute throttle position."""

    reading = parse_live_data("411180", pid=0x11)

    assert reading.value == pytest.approx(50.196, rel=0.001)
    assert reading.unit == "%"


def test_parse_live_data_raises_for_incomplete_response() -> None:
    """Raise an error when a PID response has insufficient bytes."""

    with pytest.raises(OBDResponseError):
        parse_live_data("410C0B", pid=0x0C)


def test_sensor_reading_formats_pid_as_hexadecimal() -> None:
    """Format the PID as a two-character hexadecimal string."""

    reading = parse_live_data("410D28", pid=0x0D)

    assert reading.pid_hex == "0D"
