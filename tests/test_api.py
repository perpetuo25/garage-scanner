from unittest.mock import Mock

from fastapi.testclient import TestClient

from garage_scanner.api import create_app
from garage_scanner.serial_manager import SerialDevice
from garage_scanner.services import ScannerService, ScannerState


def test_status_endpoint_returns_disconnected_state() -> None:
    client = TestClient(create_app(ScannerService(serial_manager=Mock())))

    response = client.get("/api/status")

    assert response.status_code == 200
    assert response.json() == {"state": "disconnected"}


def test_devices_endpoint_uses_scanner_service() -> None:
    serial_manager = Mock()
    serial_manager.list_devices.return_value = [
        SerialDevice("/dev/cu.usbserial-10", "USB Serial", 0x1A86, 0x7523)
    ]
    client = TestClient(create_app(ScannerService(serial_manager=serial_manager)))

    response = client.get("/api/devices")

    assert response.status_code == 200
    assert response.json() == [{
        "port": "/dev/cu.usbserial-10",
        "description": "USB Serial",
        "hardware_id": "1A86:7523",
    }]


def test_connect_and_disconnect_endpoints_delegate_to_scanner_service() -> None:
    serial_manager = Mock()
    adapter = Mock()
    service = ScannerService(
        serial_manager=serial_manager,
        adapter_factory=Mock(return_value=adapter),
    )
    client = TestClient(create_app(service))

    assert client.post("/api/connect").json() == {"state": "ready"}
    assert service.state is ScannerState.READY
    adapter.initialize.assert_called_once()

    assert client.post("/api/disconnect").json() == {"state": "disconnected"}
    serial_manager.disconnect.assert_called_once()


def test_live_data_endpoint_returns_readings_from_a_ready_scanner() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.return_value = "410C0BB8"
    client = TestClient(create_app(service))

    response = client.get("/api/live-data", params=[("pids", "12")])

    assert response.status_code == 200
    assert response.json() == [{
        "pid": 12,
        "name": "Engine speed",
        "value": 750.0,
        "unit": "rpm",
    }]


def test_live_data_endpoint_requires_a_ready_scanner() -> None:
    client = TestClient(create_app(ScannerService(serial_manager=Mock())))

    response = client.get("/api/live-data", params=[("pids", "12")])

    assert response.status_code == 409
    assert response.json()["detail"] == "The scanner is not ready."


def test_live_data_websocket_streams_selected_readings() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.return_value = "410C0BB8"
    client = TestClient(create_app(service))

    with client.websocket_connect("/ws/live-data") as websocket:
        websocket.send_json({"pids": [12], "interval": 0.1})
        payload = websocket.receive_json()

    assert payload == {"readings": [{
        "pid": 12,
        "name": "Engine speed",
        "value": 750.0,
        "unit": "rpm",
    }]}
