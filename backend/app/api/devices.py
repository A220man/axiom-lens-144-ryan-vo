"""Device management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from PIL import Image
import io
import base64

from app.api.auth import get_current_user, TokenData

router = APIRouter()

# Mock device data (production: query ADB)
_devices: dict[str, dict] = {}


class DeviceResponse(BaseModel):
    id: str
    name: str
    platform: str
    status: str
    properties: dict


class ScreenshotResponse(BaseModel):
    """Screenshot response with base64-encoded image data."""
    image_base64: str
    format: str
    device_id: str


@router.get("", response_model=list[DeviceResponse])
async def list_devices(current_user: TokenData = Depends(get_current_user)):
    return [DeviceResponse(**d) for d in _devices.values()]


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(device_id: str, current_user: TokenData = Depends(get_current_user)):
    if device_id not in _devices:
        raise HTTPException(status_code=404, detail="Device not found")
    return DeviceResponse(**_devices[device_id])


@router.post("/{device_id}/connect")
async def connect_device(device_id: str, current_user: TokenData = Depends(get_current_user)):
    # Mock connection
    if device_id not in _devices:
        _devices[device_id] = {
            "id": device_id,
            "name": f"Device {device_id}",
            "platform": "android",
            "status": "connected",
            "properties": {},
        }
    _devices[device_id]["status"] = "connected"
    return DeviceResponse(**_devices[device_id])


@router.post("/{device_id}/disconnect")
async def disconnect_device(device_id: str, current_user: TokenData = Depends(get_current_user)):
    if device_id not in _devices:
        raise HTTPException(status_code=404, detail="Device not found")
    _devices[device_id]["status"] = "disconnected"
    return DeviceResponse(**_devices[device_id])


@router.post("/{device_id}/screenshot", response_model=ScreenshotResponse)
async def capture_screenshot(
    device_id: str,
    format: str = Query("png", pattern="^(png|jpeg)$"),
    current_user: TokenData = Depends(get_current_user),
):
    """Capture a screenshot of the device screen."""
    if device_id not in _devices:
        raise HTTPException(status_code=404, detail="Device not found")
    if _devices[device_id]["status"] != "connected":
        raise HTTPException(status_code=400, detail="Device not connected")
    
    try:
        img = Image.new("RGB", (800, 480), color=(70, 130, 180))
        buf = io.BytesIO()
        img.save(buf, format=format)
        data = base64.b64encode(buf.getvalue()).decode()
        return ScreenshotResponse(
            image_base64=data,
            format=format,
            device_id=device_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Screenshot capture failed: {e}")
