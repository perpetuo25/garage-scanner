import pytest

from garage_scanner.obd import (
    NoDataOBDResponseError,
    OBDResponseError,
    parse_calibration_identifications,
    parse_calibration_verification_numbers,
    parse_vehicle_identification_number,
)


def test_parse_vehicle_identification_number() -> None:
    response = "49 02 01 31 48 47 43 4D 38 32 36 33 33 41 30 30 34 33 35 32"

    result = parse_vehicle_identification_number(response)

    assert result == "1HGCM82633A004352"


def test_parse_calibration_identifications() -> None:
    response = "49 04 01 43 41 4C 49 42 52 41 54 49 4F 4E 2D 49 44 31"

    result = parse_calibration_identifications(response)

    assert result == ("CALIBRATION-ID1",)


def test_parse_calibration_verification_numbers() -> None:
    result = parse_calibration_verification_numbers("49 06 02 12 34 56 78 9A BC DE F0")

    assert result == ("12345678", "9ABCDEF0")


def test_parse_vehicle_identification_number_rejects_invalid_length() -> None:
    with pytest.raises(OBDResponseError, match="17 ASCII characters"):
        parse_vehicle_identification_number("49 02 01 31 48 47")


def test_parse_vehicle_identification_number_preserves_no_data_response() -> None:
    with pytest.raises(NoDataOBDResponseError, match="vehicle reported no data"):
        parse_vehicle_identification_number("NO DATA")
