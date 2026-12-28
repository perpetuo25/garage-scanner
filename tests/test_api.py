from unittest.mock import Mock

from fastapi.testclient import TestClient

from garage_scanner.api import create_app
from garage_scanner.serial_manager import SerialDevice
from garage_scanner.services import ScannerService, ScannerState


def test_local_interface_is_not_cached_between_updates() -> None:
    client = TestClient(create_app(ScannerService(serial_manager=Mock())))
    for path in ("/", "/static/app.js?v=oxygen-2"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"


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


def test_connect_endpoint_is_idempotent_when_scanner_is_already_ready() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    client = TestClient(create_app(service))

    response = client.post("/api/connect")

    assert response.status_code == 200
    assert response.json() == {"state": "ready"}


def test_connect_endpoint_can_retry_after_an_initialization_error() -> None:
    serial_manager = Mock()
    failed_adapter = Mock()
    failed_adapter.initialize.side_effect = RuntimeError("Adapter initialization failed.")
    working_adapter = Mock()
    service = ScannerService(
        serial_manager=serial_manager,
        adapter_factory=Mock(side_effect=[failed_adapter, working_adapter]),
    )
    client = TestClient(create_app(service))

    assert client.post("/api/connect").status_code == 409

    response = client.post("/api/connect")

    assert response.status_code == 200
    assert response.json() == {"state": "ready"}
    working_adapter.initialize.assert_called_once()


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


def test_oxygen_sensors_endpoint_returns_selected_sensor_readings() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = ["410000001000", "41148080"]
    client = TestClient(create_app(service))

    response = client.get("/api/oxygen-sensors", params=[("pids", "20")])

    assert response.status_code == 200
    assert response.json() == [{
        "pid": 20,
        "bank": 1,
        "sensor": 1,
        "name": "Oxygen sensor bank 1, sensor 1",
        "voltage": 0.64,
        "short_term_fuel_trim": 0.0,
        "status": "available",
        "raw_response": "41148080",
        "error": None,
        "location_confirmed": None,
        "presence_response": None,
    }]


def test_oxygen_readings_preserve_other_sensors_after_no_data() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "410000003800", "411303", "NO DATA", "411580FF",
    ]
    response = TestClient(create_app(service)).get(
        "/api/oxygen-sensors", params=[("pids", 20), ("pids", 21), ("pids", 24)]
    )
    assert response.status_code == 200
    values = response.json()
    assert values[0]["status"] == "no_data"
    assert values[1]["voltage"] == 0.64
    assert values[1]["short_term_fuel_trim"] is None
    assert values[2]["status"] == "unsupported"
    assert service.adapter.query_pid.call_count == 4


def test_oxygen_readings_query_supported_pids_despite_location_conflict() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "410000003800", "411301", "41140000", "411580FF",
    ]
    response = TestClient(create_app(service)).get(
        "/api/oxygen-sensors", params=[("pids", 20), ("pids", 21)]
    )
    values = response.json()
    assert values[0]["voltage"] == 0
    assert values[1]["status"] == "available"
    assert values[1]["voltage"] == 0.64
    assert values[1]["location_confirmed"] is False
    assert values[1]["presence_response"] == "411301"
    assert service.adapter.query_pid.call_count == 4


def test_oxygen_readings_query_supported_pids_when_location_bitmap_is_zero() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "410000003800", "411300", "41149080", "411570FF",
    ]
    response = TestClient(create_app(service)).get(
        "/api/oxygen-sensors", params=[("pids", 20), ("pids", 21)]
    )
    assert response.status_code == 200
    assert [value["status"] for value in response.json()] == ["available", "available"]
    assert [value["voltage"] for value in response.json()] == [0.72, 0.56]


def test_oxygen_readings_preserve_malformed_response_as_an_error() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = ["410000003000", "411301", "411480"]
    response = TestClient(create_app(service)).get(
        "/api/oxygen-sensors", params=[("pids", 20)]
    )
    assert response.status_code == 200
    reading = response.json()[0]
    assert reading["status"] == "error"
    assert reading["voltage"] is None
    assert reading["raw_response"] == "411480"
    assert "two data bytes" in reading["error"]


def test_readiness_endpoint_returns_since_clear_and_current_drive_status() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "410181076540",
        "414100070100",
    ]
    client = TestClient(create_app(service))

    response = client.get("/api/readiness")

    assert response.status_code == 200
    body = response.json()
    assert body["since_clear"]["mil_on"] is True
    assert body["since_clear"]["diagnostic_trouble_code_count"] == 1
    assert body["since_clear"]["ignition_type"] == "spark"
    assert body["since_clear"]["monitors"][0] == {
        "name": "Misfire", "supported": True, "complete": True,
    }
    assert body["since_clear"]["monitors"][9] == {
        "name": "Oxygen sensor heater", "supported": True, "complete": False,
    }
    assert body["current_drive"]["mil_on"] is False
    assert body["current_drive"]["monitors"][3] == {
        "name": "Catalyst", "supported": True, "complete": True,
    }


def test_readiness_endpoint_keeps_since_clear_status_when_current_drive_is_unavailable() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = ["410100070100", "NO DATA"]
    client = TestClient(create_app(service))

    response = client.get("/api/readiness")

    assert response.status_code == 200
    assert response.json()["since_clear"]["mil_on"] is False
    assert response.json()["current_drive"] is None


def test_vehicle_endpoint_returns_the_vin_when_the_vehicle_provides_it() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.return_value = "4902013146544250314A58313233343536373839"
    client = TestClient(create_app(service))

    response = client.get("/api/vehicle")

    assert response.status_code == 200
    assert response.json() == {"vin": "1FTBP1JX123456789"}


def test_vehicle_endpoint_returns_no_vin_when_mode_nine_is_unavailable() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.return_value = "NO DATA"
    client = TestClient(create_app(service))

    response = client.get("/api/vehicle")

    assert response.status_code == 200
    assert response.json() == {"vin": None}


def test_vehicle_information_endpoint_returns_available_mode_nine_values() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "4902013146544250314A58313233343536373839",
        "49040143414C4942524154494F4E2D494431",
        "490602123456789ABCDEF0",
    ]
    client = TestClient(create_app(service))

    response = client.get("/api/vehicle-information")

    assert response.status_code == 200
    assert response.json() == {
        "vin": "1FTBP1JX123456789",
        "calibration_ids": ["CALIBRATION-ID1"],
        "calibration_verification_numbers": ["12345678", "9ABCDEF0"],
    }


def test_vehicle_information_endpoint_keeps_available_values_when_others_are_missing() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "NO DATA",
        "49040143414C4942524154494F4E2D494431",
        "NO DATA",
    ]
    client = TestClient(create_app(service))

    response = client.get("/api/vehicle-information")

    assert response.status_code == 200
    assert response.json() == {
        "vin": None,
        "calibration_ids": ["CALIBRATION-ID1"],
        "calibration_verification_numbers": [],
    }


def test_adapter_diagnostics_endpoint_returns_the_active_protocol() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.identify.return_value = "ELM327 v1.5"
    service.adapter.describe_active_protocol.return_value = "SAE J1850 PWM"
    service.adapter.get_active_protocol_number.return_value = "A1"
    client = TestClient(create_app(service))

    response = client.get("/api/adapter-diagnostics")

    assert response.status_code == 200
    assert response.json() == {
        "adapter_identity": "ELM327 v1.5",
        "protocol_description": "SAE J1850 PWM",
        "protocol_number": "A1",
    }


def test_freeze_frame_endpoint_returns_the_triggering_dtc_and_readings() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.side_effect = [
        "42020113",
        "420480",
        "42057F",
        "420C0BB8",
        "420D28",
        "420F32",
        "421001F4",
        "421180",
    ]
    client = TestClient(create_app(service))

    response = client.get("/api/freeze-frame")

    assert response.status_code == 200
    assert response.json() == {
        "dtc": "P0113",
        "readings": [
            {"pid": 4, "name": "Calculated engine load", "value": 50.19607843137255, "unit": "%"},
            {"pid": 5, "name": "Engine coolant temperature", "value": 87, "unit": "°C"},
            {"pid": 12, "name": "Engine speed", "value": 750.0, "unit": "rpm"},
            {"pid": 13, "name": "Vehicle speed", "value": 40, "unit": "km/h"},
            {"pid": 15, "name": "Intake air temperature", "value": 10, "unit": "°C"},
            {"pid": 16, "name": "Mass air flow rate", "value": 5.0, "unit": "g/s"},
            {"pid": 17, "name": "Absolute throttle position", "value": 50.19607843137255, "unit": "%"},
        ],
    }


def test_freeze_frame_endpoint_reports_when_no_frame_is_available() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_pid.return_value = "NO DATA"
    client = TestClient(create_app(service))

    response = client.get("/api/freeze-frame")

    assert response.status_code == 200
    assert response.json() == {"dtc": None, "readings": []}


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


def test_dtc_endpoint_reads_and_clears_codes_after_confirmation() -> None:
    service = ScannerService(serial_manager=Mock())
    service.state = ScannerState.READY
    service.adapter = Mock()
    service.adapter.query_service.side_effect = ["4301130000", "NO DATA", "NO DATA", "44"]
    client = TestClient(create_app(service))

    assert client.get("/api/dtcs").json() == {"stored": ["P0113"], "pending": [], "permanent": []}
    assert client.post("/api/dtcs/clear", json={"confirmation": "CLEAR"}).status_code == 200
