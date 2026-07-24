import pytest

from garage_scanner.obd import (
    DiagnosticTroubleCode,
    OBDResponseError,
    parse_freeze_frame_dtc,
    parse_freeze_frame_reading,
)


def test_parse_freeze_frame_dtc() -> None:
    result = parse_freeze_frame_dtc("42 02 01 13")

    assert result == DiagnosticTroubleCode(code="P0113")


def test_parse_freeze_frame_dtc_returns_none_for_an_empty_frame() -> None:
    result = parse_freeze_frame_dtc("42 02 00 00")

    assert result is None


def test_parse_freeze_frame_dtc_returns_none_when_adapter_returns_no_data() -> None:
    result = parse_freeze_frame_dtc("NO DATA")

    assert result is None


def test_parse_freeze_frame_reading() -> None:
    reading = parse_freeze_frame_reading("42 0C 0B B8", pid=0x0C)

    assert reading.name == "Engine speed"
    assert reading.value == 750
    assert reading.unit == "rpm"


def test_parse_freeze_frame_reading_rejects_a_live_data_response() -> None:
    with pytest.raises(OBDResponseError, match="expected prefix 420C"):
        parse_freeze_frame_reading("41 0C 0B B8", pid=0x0C)
