from unittest.mock import MagicMock, patch

import pytest
import serial

from garage_scanner.serial_manager import (
    SerialConnectionError,
    SerialDevice,
    SerialDeviceNotFoundError,
    SerialManager,
)


def build_mock_port(
    device: str = "/dev/cu.usbserial-test",
    description: str = "USB Serial",
    vid: int | None = 0x1A86,
    pid: int | None = 0x7523,
) -> MagicMock:
    """Create a simulated serial port returned by pySerial."""

    port = MagicMock()
    port.device = device
    port.description = description
    port.vid = vid
    port.pid = pid

    return port


def test_list_devices() -> None:
    """Return available serial ports using the internal device model."""

    mock_port = build_mock_port()

    with patch(
        "garage_scanner.serial_manager.list_ports.comports",
        return_value=[mock_port],
    ):
        manager = SerialManager()
        devices = manager.list_devices()

    assert len(devices) == 1
    assert devices[0].port == "/dev/cu.usbserial-test"
    assert devices[0].description == "USB Serial"
    assert devices[0].hardware_id == "1A86:7523"


def test_find_supported_device() -> None:
    """Return a serial device with a supported VID and PID."""

    supported_port = build_mock_port()

    with patch(
        "garage_scanner.serial_manager.list_ports.comports",
        return_value=[supported_port],
    ):
        manager = SerialManager()
        device = manager.find_supported_device()

    assert device.port == "/dev/cu.usbserial-test"
    assert device.hardware_id == "1A86:7523"


def test_find_supported_device_raises_error() -> None:
    """Raise an error when no supported serial device is available."""

    unsupported_port = build_mock_port(
        vid=0x0000,
        pid=0x0000,
    )

    with patch(
        "garage_scanner.serial_manager.list_ports.comports",
        return_value=[unsupported_port],
    ):
        manager = SerialManager()

        with pytest.raises(SerialDeviceNotFoundError):
            manager.find_supported_device()


def test_connect() -> None:
    """Open a serial connection using the selected device."""

    device = SerialDevice(
        port="/dev/cu.usbserial-test",
        description="USB Serial",
        vid=0x1A86,
        pid=0x7523,
    )

    mock_connection = MagicMock()
    mock_connection.is_open = True

    with patch(
        "garage_scanner.serial_manager.serial.Serial",
        return_value=mock_connection,
    ):
        manager = SerialManager()
        connection = manager.connect(device)

    assert connection is mock_connection
    assert manager.is_connected is True


def test_connect_raises_error() -> None:
    """Translate pySerial errors into an application connection error."""

    device = SerialDevice(
        port="/dev/cu.usbserial-test",
        description="USB Serial",
        vid=0x1A86,
        pid=0x7523,
    )

    with patch(
        "garage_scanner.serial_manager.serial.Serial",
        side_effect=serial.SerialException("Port unavailable"),
    ):
        manager = SerialManager()

        with pytest.raises(SerialConnectionError):
            manager.connect(device)


def test_disconnect() -> None:
    """Close the active serial connection."""

    mock_connection = MagicMock()
    mock_connection.is_open = True

    manager = SerialManager()
    manager.connection = mock_connection

    manager.disconnect()

    mock_connection.close.assert_called_once()
    assert manager.connection is None
    assert manager.is_connected is False
