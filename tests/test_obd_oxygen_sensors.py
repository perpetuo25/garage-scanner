import pytest

from garage_scanner.obd import OBDResponseError, parse_conventional_oxygen_sensor
from garage_scanner.obd.oxygen_sensors import parse_oxygen_sensor_presence


def test_oxygen_presence_uses_low_bits_for_bank_one() -> None:
    assert parse_oxygen_sensor_presence("411333") == [0x14, 0x15, 0x18, 0x19]


def test_oxygen_presence_keeps_empty_bitmap() -> None:
    assert parse_oxygen_sensor_presence("411300") == []


def test_oxygen_presence_rejects_a_different_pid() -> None:
    with pytest.raises(OBDResponseError, match="expected prefix 4113"):
        parse_oxygen_sensor_presence("41140000")


def test_oxygen_trim_ff_means_not_applicable() -> None:
    reading = parse_conventional_oxygen_sensor("411580FF", 0x15)
    assert reading.voltage == pytest.approx(0.64)
    assert reading.short_term_fuel_trim is None


def test_zero_voltage_is_preserved_with_raw_response() -> None:
    reading = parse_conventional_oxygen_sensor("41140000", 0x14)
    assert reading.voltage == 0
    assert reading.raw_response == "41140000"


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
