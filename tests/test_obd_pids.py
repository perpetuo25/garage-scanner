import pytest

from garage_scanner.obd import get_pid_definition


def test_get_coolant_temperature_definition() -> None:
    """Return the definition for coolant temperature."""

    definition = get_pid_definition(0x05)

    assert definition.pid == 0x05
    assert definition.name == "Engine coolant temperature"
    assert definition.unit == "°C"
    assert definition.byte_count == 1


def test_get_pid_definition_raises_for_unknown_pid() -> None:
    """Raise an error when the PID is not defined."""

    with pytest.raises(KeyError):
        get_pid_definition(0x99)
