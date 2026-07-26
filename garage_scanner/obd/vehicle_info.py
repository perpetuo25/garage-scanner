from garage_scanner.obd.exceptions import OBDResponseError
from garage_scanner.obd.response import extract_response_data


VEHICLE_INFORMATION_SERVICE = 0x09
VIN_PID = 0x02
CALIBRATION_ID_PID = 0x04
CALIBRATION_VERIFICATION_NUMBER_PID = 0x06


def parse_vehicle_identification_number(response: str) -> str:
    """Parse a Mode 09 PID 02 vehicle identification number response."""

    data = _extract_information_data(response, VIN_PID)
    vin = _decode_ascii(data, "VIN")

    if len(vin) != 17:
        raise OBDResponseError("The VIN must contain exactly 17 ASCII characters.")

    return vin


def parse_calibration_identifications(response: str) -> tuple[str, ...]:
    """Parse the calibration identifiers returned by Mode 09 PID 04."""

    data = _extract_mode_nine_data(response, CALIBRATION_ID_PID)
    count, calibration_data = _extract_item_count(data, "calibration ID")

    if len(calibration_data) % count != 0:
        raise OBDResponseError(
            "Calibration ID data cannot be divided into the reported item count."
        )

    item_length = len(calibration_data) // count
    return tuple(
        _decode_ascii(
            calibration_data[index: index + item_length],
            "calibration ID",
        )
        for index in range(0, len(calibration_data), item_length)
    )


def parse_calibration_verification_numbers(response: str) -> tuple[str, ...]:
    """Parse the calibration verification numbers from Mode 09 PID 06."""

    data = _extract_mode_nine_data(response, CALIBRATION_VERIFICATION_NUMBER_PID)
    count, cvn_data = _extract_item_count(data, "CVN")

    if len(cvn_data) != count * 4:
        raise OBDResponseError(
            "CVN data must contain four bytes for each reported item."
        )

    return tuple(
        cvn_data[index: index + 4].hex().upper()
        for index in range(0, len(cvn_data), 4)
    )


def _extract_information_data(response: str, pid: int) -> bytes:
    """Extract Mode 09 data after its one-byte information item count."""

    data = _extract_mode_nine_data(response, pid)
    _, information_data = _extract_item_count(data, f"Mode 09 PID {pid:02X}")

    return information_data


def _extract_mode_nine_data(response: str, pid: int) -> bytes:
    """Extract raw Mode 09 response data, including its item count."""

    return extract_response_data(
        response=response,
        service=VEHICLE_INFORMATION_SERVICE,
        pid=pid,
    )


def _extract_item_count(data: bytes, name: str) -> tuple[int, bytes]:
    """Split a Mode 09 item count from the remaining response data."""

    if not data:
        raise OBDResponseError(f"The {name} response does not contain an item count.")

    count = data[0]

    if count == 0:
        raise OBDResponseError(f"The {name} response reports zero items.")

    return count, data[1:]


def _decode_ascii(data: bytes, name: str) -> str:
    """Decode printable ASCII information returned by a Mode 09 PID."""

    try:
        value = data.decode("ascii")
    except UnicodeDecodeError as error:
        raise OBDResponseError(f"The {name} response is not valid ASCII.") from error

    if not value or not value.isprintable():
        raise OBDResponseError(
            f"The {name} response does not contain printable ASCII data."
        )

    return value
