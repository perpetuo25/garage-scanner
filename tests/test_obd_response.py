import pytest

from garage_scanner.obd import (
    NoDataOBDResponseError,
    OBDResponseError,
    extract_response_data,
    normalize_obd_response,
)


def test_normalize_obd_response() -> None:
    """Remove ELM327 formatting and status messages."""

    response = "SEARCHING...\r41 0F 46\r>"

    normalized = normalize_obd_response(response)

    assert normalized == "410F46"


def test_normalize_obd_response_accepts_compact_data() -> None:
    """Accept a response that is already normalized."""

    normalized = normalize_obd_response("4100BF9FB910")

    assert normalized == "4100BF9FB910"


def test_normalize_obd_response_raises_when_vehicle_reports_no_data() -> None:
    """Preserve the vehicle no-data response as a specific exception."""

    with pytest.raises(NoDataOBDResponseError, match="vehicle reported no data"):
        normalize_obd_response("NO DATA")


def test_normalize_obd_response_preserves_adapter_status_messages() -> None:
    """Report adapter status messages instead of a generic hexadecimal error."""

    with pytest.raises(OBDResponseError, match="CAN ERROR"):
        normalize_obd_response("CAN ERROR")


def test_normalize_obd_response_raises_for_incomplete_byte() -> None:
    """Raise an error for an odd number of hexadecimal characters."""

    with pytest.raises(OBDResponseError):
        normalize_obd_response("410F4")


def test_extract_response_data() -> None:
    """Extract bytes following the service and PID response prefix."""

    data = extract_response_data(
        response="41 0F 46",
        service=0x01,
        pid=0x0F,
    )

    assert data == bytes([0x46])


def test_extract_response_data_raises_for_missing_prefix() -> None:
    """Raise an error when the expected response is not present."""

    with pytest.raises(OBDResponseError):
        extract_response_data(
            response="41 05 7B",
            service=0x01,
            pid=0x0F,
        )
