import pytest

from garage_scanner.obd import (
    OBDResponseError,
    parse_supported_pids,
)
from garage_scanner.obd import (
    OBDResponseError,
    parse_supported_pids,
)


def test_parse_supported_pids() -> None:
    """Return the supported PID numbers from a four-byte bitmap."""

    response = "SEARCHING...\n4100BF9FB910"

    supported_pids = parse_supported_pids(response)

    assert supported_pids == [
        1,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        12,
        13,
        14,
        15,
        16,
        17,
        19,
        20,
        21,
        24,
        28,
    ]


def test_parse_supported_pids_accepts_spaced_response() -> None:
    """Parse an OBD response containing spaces between hexadecimal bytes."""

    response = "41 00 BF 9F B9 10"

    supported_pids = parse_supported_pids(response)

    assert 5 in supported_pids
    assert 12 in supported_pids
    assert 15 in supported_pids


def test_parse_supported_pids_raises_when_reply_is_missing() -> None:
    """Raise an error when the response does not contain PID 00 data."""

    with pytest.raises(OBDResponseError):
        parse_supported_pids("NO DATA")


def test_parse_supported_pids_raises_for_incomplete_bitmap() -> None:
    """Raise an error when the PID bitmap contains fewer than four bytes."""

    with pytest.raises(OBDResponseError):
        parse_supported_pids("4100BF9F")
