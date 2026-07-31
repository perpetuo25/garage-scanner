import pytest

from garage_scanner.obd import OBDResponseError, parse_conventional_oxygen_sensor


def test_parse_bank_one_sensor_one() -> None:
    """Decode a conventional bank 1 sensor 1 response."""

    reading = parse_conventional_oxygen_sensor("41148080", pid=0x14)

    assert reading.pid == 0x14
    assert reading.bank == 1
    assert reading.sensor == 1
    assert reading.voltage == pytest.approx(0.64)
    assert reading.short_term_fuel_trim == pytest.approx(0)


def test_parse_bank_one_sensor_two_with_searching_status() -> None:
    """Ignore an ELM327 searching status before the OBD response."""

    reading = parse_conventional_oxygen_sensor(
        "SEARCHING...\n4115FF00",
        pid=0x15,
    )

    assert reading.name == "Oxygen sensor bank 1, sensor 2"
    assert reading.voltage == pytest.approx(1.275)
    assert reading.short_term_fuel_trim == pytest.approx(-100)


def test_parse_conventional_oxygen_sensor_rejects_incomplete_data() -> None:
    """Require the voltage and fuel-trim bytes."""

    with pytest.raises(OBDResponseError, match="at least two data bytes"):
        parse_conventional_oxygen_sensor("411480", pid=0x14)


def test_parse_conventional_oxygen_sensor_rejects_non_oxygen_pid() -> None:
    """Reject PIDs that do not represent a conventional oxygen sensor."""

    with pytest.raises(ValueError, match="not a conventional oxygen sensor"):
        parse_conventional_oxygen_sensor("41148080", pid=0x13)
