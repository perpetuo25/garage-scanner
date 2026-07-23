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


def parse_dtc_response(response: str, expected_mode: int = 0x03) -> list[DiagnosticTroubleCode]:
    """Parse an OBD-II diagnostic trouble code response."""

    normalized = normalize_response(response)

    if not normalized:
        raise InvalidOBDResponseError("The DTC response is empty.")

    if normalized in {"NO DATA", "NODATA"}:
        return []

    response_bytes = _parse_hex_bytes(normalized)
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
                code=_decode_dtc(first_byte, second_byte),
            )
        )

    return trouble_codes


def _decode_dtc(first_byte: int, second_byte: int) -> str:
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

    compact_response = response.replace(" ", "")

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
