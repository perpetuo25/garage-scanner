import pytest

from garage_scanner.obd.dtc import (
    DiagnosticTroubleCode,
    parse_dtc_response,
)
from garage_scanner.obd.exceptions import InvalidOBDResponseError


def test_parse_single_stored_powertrain_dtc() -> None:
    response = "43 01 13 00 00"

    result = parse_dtc_response(response)

    assert result == [
        DiagnosticTroubleCode(code="P0113"),
    ]


def test_parse_multiple_stored_dtcs() -> None:
    response = "43 01 13 01 71 00 00"

    result = parse_dtc_response(response)

    assert result == [
        DiagnosticTroubleCode(code="P0113"),
        DiagnosticTroubleCode(code="P0171"),
    ]


def test_parse_chassis_dtc() -> None:
    response = "43 41 23"

    result = parse_dtc_response(response)

    assert result == [
        DiagnosticTroubleCode(code="C0123"),
    ]


def test_parse_body_dtc() -> None:
    response = "43 81 05"

    result = parse_dtc_response(response)

    assert result == [
        DiagnosticTroubleCode(code="B0105"),
    ]


def test_parse_network_dtc() -> None:
    response = "43 C1 00"

    result = parse_dtc_response(response)

    assert result == [
        DiagnosticTroubleCode(code="U0100"),
    ]


def test_ignore_empty_dtc_bytes() -> None:
    response = "43 01 13 00 00 00 00"

    result = parse_dtc_response(response)

    assert result == [
        DiagnosticTroubleCode(code="P0113"),
    ]


def test_return_empty_list_when_adapter_returns_no_data() -> None:
    result = parse_dtc_response("NO DATA")

    assert result == []


def test_raise_error_when_response_mode_is_missing() -> None:
    with pytest.raises(
        InvalidOBDResponseError,
        match="Expected response mode 43 was not found",
    ):
        parse_dtc_response("41 0C 1A F8")


def test_raise_error_for_invalid_hexadecimal_response() -> None:
    with pytest.raises(
        InvalidOBDResponseError,
        match="invalid hexadecimal data",
    ):
        parse_dtc_response("43 ZZ 13")


def test_raise_error_for_incomplete_dtc_byte_pair() -> None:
    with pytest.raises(
        InvalidOBDResponseError,
        match="incomplete DTC byte pair",
    ):
        parse_dtc_response("43 01")
