import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.websockets import WebSocketDisconnect
from pydantic import BaseModel

from garage_scanner.services.scanner import ScannerService


class ScannerStatusResponse(BaseModel):
    """Describe the current scanner connection state."""

    state: str


class SerialDeviceResponse(BaseModel):
    """Describe a serial device available to the local application."""

    port: str
    description: str
    hardware_id: str


class SensorReadingResponse(BaseModel):
    """Represent one decoded sensor reading returned by the local API."""

    pid: int
    name: str
    value: int | float
    unit: str


class OxygenSensorReadingResponse(BaseModel):
    """Represent a conventional oxygen-sensor reading returned by the API."""

    pid: int
    bank: int
    sensor: int
    name: str
    voltage: float
    short_term_fuel_trim: float


class LiveDataStreamRequest(BaseModel):
    """Configure the PID selection and interval of a live-data stream."""

    pids: list[int]
    interval: float = 0.5

class ClearDtcRequest(BaseModel):
    confirmation: str


def create_app(scanner_service: ScannerService | None = None) -> FastAPI:
    """Create the local Garage Scanner FastAPI application."""

    app = FastAPI(title="Garage Scanner", version="0.1.0")
    app.state.scanner_service = scanner_service or ScannerService()
    static_directory = Path(__file__).parent.parent / "web" / "static"

    @app.get("/api/status", response_model=ScannerStatusResponse)
    def get_status(request: Request) -> ScannerStatusResponse:
        service = _get_scanner_service(request)
        return ScannerStatusResponse(state=service.state.value)

    @app.get("/api/devices", response_model=list[SerialDeviceResponse])
    def get_devices(request: Request) -> list[SerialDeviceResponse]:
        service = _get_scanner_service(request)
        return [
            SerialDeviceResponse(
                port=device.port,
                description=device.description,
                hardware_id=device.hardware_id,
            )
            for device in service.list_devices()
        ]

    @app.post("/api/connect", response_model=ScannerStatusResponse)
    def connect(request: Request) -> ScannerStatusResponse:
        service = _get_scanner_service(request)

        try:
            service.connect()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return ScannerStatusResponse(state=service.state.value)

    @app.post("/api/disconnect", response_model=ScannerStatusResponse)
    def disconnect(request: Request) -> ScannerStatusResponse:
        service = _get_scanner_service(request)
        service.disconnect()

        return ScannerStatusResponse(state=service.state.value)

    @app.get("/api/live-data", response_model=list[SensorReadingResponse])
    def get_live_data(
        request: Request,
        pids: list[int] = Query(min_length=1),
    ) -> list[SensorReadingResponse]:
        service = _get_scanner_service(request)

        try:
            readings = service.read_live_data(pids)
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return [
            SensorReadingResponse(
                pid=reading.pid,
                name=reading.name,
                value=reading.value,
                unit=reading.unit,
            )
            for reading in readings
        ]

    @app.get(
        "/api/oxygen-sensors",
        response_model=list[OxygenSensorReadingResponse],
    )
    def get_oxygen_sensors(
        request: Request,
        pids: list[int] = Query(min_length=1),
    ) -> list[OxygenSensorReadingResponse]:
        """Return selected conventional oxygen-sensor readings."""

        service = _get_scanner_service(request)

        try:
            readings = service.read_conventional_oxygen_sensors(pids)
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

        return [
            OxygenSensorReadingResponse(
                pid=reading.pid,
                bank=reading.bank,
                sensor=reading.sensor,
                name=reading.name,
                voltage=reading.voltage,
                short_term_fuel_trim=reading.short_term_fuel_trim,
            )
            for reading in readings
        ]

    @app.get("/api/dtcs")
    def get_dtcs(request: Request) -> dict[str, list[str]]:
        service = _get_scanner_service(request)
        try:
            groups = service.read_diagnostic_trouble_codes()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return {name: [dtc.code for dtc in codes] for name, codes in groups.items()}

    @app.post("/api/dtcs/clear", response_model=ScannerStatusResponse)
    def clear_dtcs(request: Request, body: ClearDtcRequest) -> ScannerStatusResponse:
        if body.confirmation != "CLEAR":
            raise HTTPException(status_code=400, detail="Explicit CLEAR confirmation is required.")
        service = _get_scanner_service(request)
        try:
            service.clear_diagnostic_trouble_codes()
        except Exception as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return ScannerStatusResponse(state=service.state.value)

    @app.websocket("/ws/live-data")
    async def stream_live_data(websocket: WebSocket) -> None:
        await websocket.accept()

        try:
            configuration = LiveDataStreamRequest.model_validate(
                await websocket.receive_json()
            )
            if not configuration.pids:
                await websocket.close(code=1008, reason="At least one PID is required.")
                return
            if configuration.interval < 0.1:
                await websocket.close(code=1008, reason="Interval must be at least 0.1.")
                return

            service = _get_scanner_service(websocket)
            while True:
                try:
                    readings = await asyncio.to_thread(
                        service.read_live_data,
                        configuration.pids,
                    )
                except Exception as error:
                    await websocket.send_json({"error": str(error)})
                    await asyncio.sleep(configuration.interval)
                    continue
                await websocket.send_json({
                    "readings": [
                        SensorReadingResponse(
                            pid=reading.pid,
                            name=reading.name,
                            value=reading.value,
                            unit=reading.unit,
                        ).model_dump()
                        for reading in readings
                    ]
                })
                await asyncio.sleep(configuration.interval)
        except (WebSocketDisconnect, RuntimeError):
            return

    @app.get("/", include_in_schema=False)
    def get_web_interface() -> FileResponse:
        return FileResponse(static_directory / "index.html")

    app.mount("/static", StaticFiles(directory=static_directory), name="static")
    return app


def _get_scanner_service(request: Request | WebSocket) -> ScannerService:
    """Return the scanner service configured for this application instance."""

    return request.app.state.scanner_service
