from unittest.mock import Mock

import pytest

from garage_scanner.elm327 import ELM327


def create_adapter() -> ELM327:
    """Create an ELM327 instance with a mocked serial manager."""

    serial_manager = Mock()

    return ELM327(serial_manager)


def test_query_pid_sends_formatted_mode_one_command() -> None:
    """Send a Mode 01 command using a hexadecimal PID."""

    adapter = create_adapter()
    adapter.send_command = Mock(return_value="41057F")

    response = adapter.query_pid(0x05)

    adapter.send_command.assert_called_once_with("0105", timeout=5.0)
    assert response == "41057F"


def test_query_service_sends_a_service_only_command() -> None:
    """Send an OBD-II service request that does not include a PID."""

    adapter = create_adapter()
    adapter.send_command = Mock(return_value="4701710000")

    response = adapter.query_service(0x07)

    adapter.send_command.assert_called_once_with("07", timeout=5.0)
    assert response == "4701710000"


def test_query_service_rejects_an_invalid_service() -> None:
    """Reject a service number outside the one-byte OBD-II range."""

    adapter = create_adapter()

    with pytest.raises(
        ValueError,
        match="The OBD-II service must be between 0x00 and 0xFF.",
    ):
        adapter.query_service(0x100)


def test_query_pid_accepts_a_custom_service() -> None:
    """Send a PID request using a custom OBD-II service."""

    adapter = create_adapter()
    adapter.send_command = Mock(return_value="42057F")

    response = adapter.query_pid(pid=0x05, service=0x02)

    adapter.send_command.assert_called_once_with("0205", timeout=5.0)
    assert response == "42057F"


def test_query_pid_formats_single_digit_values() -> None:
    """Format service and PID values using two hexadecimal characters."""

    adapter = create_adapter()
    adapter.send_command = Mock(return_value="410401")

    adapter.query_pid(pid=0x04, service=0x01)

    adapter.send_command.assert_called_once_with("0104", timeout=5.0)


def test_query_pid_formats_uppercase_hexadecimal_values() -> None:
    """Format PID commands using uppercase hexadecimal characters."""

    adapter = create_adapter()
    adapter.send_command = Mock(return_value="411A00")

    adapter.query_pid(0x1A)

    adapter.send_command.assert_called_once_with("011A", timeout=5.0)


def test_query_pid_rejects_negative_pid() -> None:
    """Reject a negative PID value."""

    adapter = create_adapter()

    with pytest.raises(
        ValueError,
        match="The OBD-II PID must be between 0x00 and 0xFF.",
    ):
        adapter.query_pid(-1)


def test_query_pid_rejects_pid_above_one_byte() -> None:
    """Reject a PID value greater than one byte."""

    adapter = create_adapter()

    with pytest.raises(
        ValueError,
        match="The OBD-II PID must be between 0x00 and 0xFF.",
    ):
        adapter.query_pid(0x100)


def test_query_pid_rejects_negative_service() -> None:
    """Reject a negative OBD-II service value."""

    adapter = create_adapter()

    with pytest.raises(
        ValueError,
        match="The OBD-II service must be between 0x00 and 0xFF.",
    ):
        adapter.query_pid(0x05, service=-1)


def test_query_pid_rejects_service_above_one_byte() -> None:
    """Reject an OBD-II service value greater than one byte."""

    adapter = create_adapter()

    with pytest.raises(
        ValueError,
        match="The OBD-II service must be between 0x00 and 0xFF.",
    ):
        adapter.query_pid(0x05, service=0x100)


def test_query_supported_pids_uses_generic_pid_query() -> None:
    """Request the first supported PID bitmap through the generic method."""

    adapter = create_adapter()
    adapter.query_pid = Mock(return_value="4100BF9FB910")

    response = adapter.query_supported_pids()

    adapter.query_pid.assert_called_once_with(0x00)
    assert response == "4100BF9FB910"


def test_adapter_protocol_commands_use_elm_at_commands() -> None:
    adapter = create_adapter()
    adapter.send_command = Mock(side_effect=["SAE J1850 PWM", "A1"])

    description = adapter.describe_active_protocol()
    number = adapter.get_active_protocol_number()

    assert description == "SAE J1850 PWM"
    assert number == "A1"
    assert adapter.send_command.call_args_list == [
        (("ATDP",), {}),
        (("ATDPN",), {}),
    ]
