from __future__ import annotations

from dataclasses import dataclass

from garage_scanner.obd.exceptions import InvalidOBDResponseError
from garage_scanner.obd.response import normalize_response


@dataclass(frozen=True)
class DiagnosticTroubleCode:
    code: str
    description: str | None = None


SYSTEM_PREFIXES = {
    0b00: "P",
    0b01: "C",
    0b10: "B",
    0b11: "U",
}


def parse_stored_dtc_response(response: str) -> list[DiagnosticTroubleCode]:
    """Parse a Mode 03 response containing stored DTCs."""

    return parse_dtc_response(response, expected_mode=0x03)


def parse_pending_dtc_response(response: str) -> list[DiagnosticTroubleCode]:
    """Parse a Mode 07 response containing pending DTCs."""

    return parse_dtc_response(response, expected_mode=0x07)


def parse_permanent_dtc_response(response: str) -> list[DiagnosticTroubleCode]:
    """Parse a Mode 0A response containing permanent DTCs."""

    return parse_dtc_response(response, expected_mode=0x0A)


def validate_clear_dtc_response(response: str) -> None:
    """Validate the positive response to a Mode 04 clear-DTC request."""

    normalized = normalize_response(response)

    if not normalized:
        raise InvalidOBDResponseError("The clear-DTC response is empty.")

    response_bytes = _parse_hex_bytes(_normalize_dtc_response(response))

    if not response_bytes or any(byte != 0x44 for byte in response_bytes):
        raise InvalidOBDResponseError(
            "Expected positive response 44 to the clear-DTC request."
        )


def parse_dtc_response(response: str, expected_mode: int = 0x03) -> list[DiagnosticTroubleCode]:
    """Parse an OBD-II diagnostic trouble code response."""

    normalized = normalize_response(response)

    if not normalized:
        raise InvalidOBDResponseError("The DTC response is empty.")

    if normalized in {"NO DATA", "NODATA"}:
        return []

    normalized_response = _normalize_dtc_response(response)
    if normalized_response.upper() in {"NO DATA", "NODATA"}:
        return []

    response_bytes = _parse_hex_bytes(normalized_response)
    expected_response_mode = expected_mode + 0x40

    try:
        mode_index = response_bytes.index(expected_response_mode)
    except ValueError as error:
        raise InvalidOBDResponseError(
            f"Expected response mode {expected_response_mode:02X} was not found."
        ) from error

    dtc_bytes = response_bytes[mode_index + 1:]

    if len(dtc_bytes) % 2 != 0:
        raise InvalidOBDResponseError(
            "The DTC response contains an incomplete DTC byte pair."
        )

    trouble_codes: list[DiagnosticTroubleCode] = []

    for index in range(0, len(dtc_bytes) - 1, 2):
        first_byte = dtc_bytes[index]
        second_byte = dtc_bytes[index + 1]

        if first_byte == 0x00 and second_byte == 0x00:
            continue

        trouble_codes.append(
            DiagnosticTroubleCode(
                code=decode_dtc_bytes(first_byte, second_byte),
            )
        )

    return trouble_codes


def decode_dtc_bytes(first_byte: int, second_byte: int) -> str:
    """Decode two bytes into a standard five-character DTC."""

    system_bits = (first_byte & 0b11000000) >> 6
    first_digit = (first_byte & 0b00110000) >> 4
    second_digit = first_byte & 0b00001111
    third_digit = (second_byte & 0b11110000) >> 4
    fourth_digit = second_byte & 0b00001111

    prefix = SYSTEM_PREFIXES[system_bits]

    return (
        f"{prefix}"
        f"{first_digit:X}"
        f"{second_digit:X}"
        f"{third_digit:X}"
        f"{fourth_digit:X}"
    )


def _parse_hex_bytes(response: str) -> list[int]:
    """Convert a normalized hexadecimal response into integer bytes."""

    compact_response = "".join(response.split())

    if len(compact_response) % 2 != 0:
        raise InvalidOBDResponseError(
            "The DTC response contains an incomplete hexadecimal byte."
        )

    try:
        return [
            int(compact_response[index: index + 2], 16)
            for index in range(0, len(compact_response), 2)
        ]
    except ValueError as error:
        raise InvalidOBDResponseError(
            f"The DTC response contains invalid hexadecimal data: {response}"
        ) from error


def _normalize_dtc_response(response: str) -> str:
    """Remove ELM327 search status lines without masking malformed DTC data."""

    return "\n".join(
        line
        for line in normalize_response(response).splitlines()
        if line.upper() not in {"SEARCHING", "SEARCHING..."}
    )
