import pytest

from garage_scanner.obd import (
    OBDResponseError,
    parse_readiness_current_drive,
    parse_readiness_since_clear,
)


def test_parse_spark_ignition_readiness_status() -> None:
    status = parse_readiness_since_clear("41 01 81 07 65 40")

    monitors = {monitor.name: monitor for monitor in status.monitors}

    assert status.mil_on is True
    assert status.diagnostic_trouble_code_count == 1
    assert status.ignition_type == "spark"
    assert monitors["Misfire"].complete is True
    assert monitors["Catalyst"].complete is True
    assert monitors["Oxygen sensor heater"].complete is False
    assert monitors["Secondary air system"].supported is False
    assert monitors["Secondary air system"].complete is None


def test_parse_compression_ignition_readiness_status() -> None:
    status = parse_readiness_since_clear("41 01 00 0F 21 00")

    monitors = {monitor.name: monitor for monitor in status.monitors}

    assert status.mil_on is False
    assert status.diagnostic_trouble_code_count == 0
    assert status.ignition_type == "compression"
    assert monitors["NMHC catalyst"].complete is True
    assert monitors["Exhaust gas sensor"].complete is True
    assert "Oxygen sensor" not in monitors


def test_parse_current_drive_readiness_status() -> None:
    status = parse_readiness_current_drive("41 41 00 07 01 00")

    assert status.ignition_type == "spark"
    assert status.monitors[0].name == "Misfire"


def test_parse_readiness_rejects_an_incomplete_response() -> None:
    with pytest.raises(OBDResponseError, match="requires four data bytes"):
        parse_readiness_since_clear("41 01 80 07 65")
