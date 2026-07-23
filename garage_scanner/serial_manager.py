from __future__ import annotations

import time
from dataclasses import dataclass

import serial
from serial.tools import list_ports
from serial.tools.list_ports_common import ListPortInfo


class SerialDeviceNotFoundError(Exception):
    """Raised when no compatible USB serial device is found."""


class SerialConnectionError(Exception):
    """Raised when the serial connection cannot be opened."""


@dataclass(frozen=True)
class SerialDevice:
    port: str
    description: str
    vid: int | None
    pid: int | None

    @property
    def hardware_id(self) -> str:
        if self.vid is None or self.pid is None:
            return "Unknown"

        return f"{self.vid:04X}:{self.pid:04X}"


class SerialManager:
    DEFAULT_BAUDRATE = 38_400
    CONNECTION_ATTEMPTS = 2
    CONNECTION_RETRY_DELAY = 0.5

    SUPPORTED_DEVICES = {
        (0x1A86, 0x7523),
        (0x0403, 0x6001),
        (0x10C4, 0xEA60),
        (0x067B, 0x2303),
    }

    def __init__(self, baudrate: int = DEFAULT_BAUDRATE) -> None:
        self.baudrate = baudrate
        self.connection: serial.Serial | None = None

    def list_devices(self) -> list[SerialDevice]:
        return [
            self._build_device(port)
            for port in list_ports.comports()
        ]

    def find_supported_device(self) -> SerialDevice:
        for port in list_ports.comports():
            if (port.vid, port.pid) in self.SUPPORTED_DEVICES:
                return self._build_device(port)

        raise SerialDeviceNotFoundError(
            "No se encontró un adaptador USB serial compatible."
        )

    def connect(self, device: SerialDevice | None = None) -> serial.Serial:
        if self.connection and self.connection.is_open:
            return self.connection

        selected_device = device or self.find_supported_device()
        last_error: Exception | None = None

        for attempt in range(self.CONNECTION_ATTEMPTS):
            try:
                self.connection = serial.Serial(
                    port=selected_device.port,
                    baudrate=self.baudrate,
                    timeout=1,
                    write_timeout=1,
                )

                return self.connection
            except (serial.SerialException, OSError) as error:
                last_error = error
                self.connection = None

                if attempt < self.CONNECTION_ATTEMPTS - 1:
                    time.sleep(self.CONNECTION_RETRY_DELAY)

        raise SerialConnectionError(
            f"No se pudo abrir el puerto {selected_device.port}: "
            f"{last_error}"
        ) from last_error

    def disconnect(self) -> None:
        if self.connection and self.connection.is_open:
            self.connection.close()

        self.connection = None

    @property
    def is_connected(self) -> bool:
        return bool(self.connection and self.connection.is_open)

    @staticmethod
    def _build_device(port: ListPortInfo) -> SerialDevice:
        return SerialDevice(
            port=port.device,
            description=port.description or "Unknown",
            vid=port.vid,
            pid=port.pid,
        )
