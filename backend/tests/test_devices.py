"""Device management tests."""

import pytest
from httpx import AsyncClient, ASGITransport
from app.main import create_app
from jose import jwt
from datetime import datetime, UTC, timedelta


TEST_USER_ID = "test-user-123"


def create_test_token(user_id: str = TEST_USER_ID) -> str:
    """Create a test JWT token (no signature verification in demo)."""
    payload = {
        "sub": user_id,
        "preferred_username": "testuser",
        "email": "test@example.com",
        "realm_access": {"roles": ["user"]},
        "exp": datetime.now(UTC) + timedelta(hours=1),
        "iat": datetime.now(UTC),
    }
    # No key needed since verify_signature=False in auth
    return jwt.encode(payload, "test-secret", algorithm="HS256")


TEST_TOKEN = create_test_token()


@pytest.fixture
async def client():
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_client():
    app = create_app()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": f"Bearer {TEST_TOKEN}"}
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_list_devices_empty(auth_client: AsyncClient):
    response = await auth_client.get("/api/v1/devices")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_connect_device(auth_client: AsyncClient):
    response = await auth_client.post("/api/v1/devices/emulator-5554/connect")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "emulator-5554"
    assert data["status"] == "connected"


@pytest.mark.asyncio
async def test_get_device(auth_client: AsyncClient):
    await auth_client.post("/api/v1/devices/emulator-5554/connect")
    response = await auth_client.get("/api/v1/devices/emulator-5554")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "emulator-5554"


@pytest.mark.asyncio
async def test_disconnect_device(auth_client: AsyncClient):
    await auth_client.post("/api/v1/devices/emulator-5554/connect")
    response = await auth_client.post("/api/v1/devices/emulator-5554/disconnect")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "disconnected"


@pytest.mark.asyncio
async def test_get_nonexistent_device(auth_client: AsyncClient):
    response = await auth_client.get("/api/v1/devices/nonexistent")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_unauthorized_access(client: AsyncClient):
    """Test that endpoints require authentication."""
    response = await client.get("/api/v1/devices")
    assert response.status_code == 401

    response = await client.post("/api/v1/devices/emulator-5554/connect")
    assert response.status_code == 401

    response = await client.get("/api/v1/devices/emulator-5554")
    assert response.status_code == 401

    response = await client.post("/api/v1/devices/emulator-5554/disconnect")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_capture_screenshot(auth_client: AsyncClient):
    """Test capturing a screenshot of a connected device."""
    # First connect a device
    await auth_client.post("/api/v1/devices/emulator-5554/connect")
    
    # Capture screenshot with default format (png)
    response = await auth_client.post("/api/v1/devices/emulator-5554/screenshot")
    assert response.status_code == 200
    data = response.json()
    assert "image_base64" in data
    assert data["format"] == "png"
    assert data["device_id"] == "emulator-5554"
    # Verify it's valid base64
    import base64
    base64.b64decode(data["image_base64"])


@pytest.mark.asyncio
async def test_capture_screenshot_unauthenticated(client: AsyncClient):
    """Test that screenshot endpoint requires authentication."""
    response = await client.post("/api/v1/devices/emulator-5554/screenshot")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_capture_screenshot_jpeg_format(auth_client: AsyncClient):
    """Test capturing a screenshot in jpeg format."""
    await auth_client.post("/api/v1/devices/emulator-5554/connect")
    response = await auth_client.post("/api/v1/devices/emulator-5554/screenshot?format=jpeg")
    assert response.status_code == 200
    data = response.json()
    assert data["format"] == "jpeg"
    assert "image_base64" in data
    # Verify it's valid base64
    import base64
    base64.b64decode(data["image_base64"])


@pytest.mark.asyncio
async def test_capture_screenshot_unconnected_device(auth_client: AsyncClient):
    """Test that screenshot endpoint returns 400 when device is not connected."""
    # Connect a device
    await auth_client.post("/api/v1/devices/emulator-5554/connect")
    # Verify it's connected
    resp = await auth_client.get("/api/v1/devices/emulator-5554")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "connected"
    # Disconnect the device
    await auth_client.post("/api/v1/devices/emulator-5554/disconnect")
    # Now capture screenshot - should return 400
    response = await auth_client.post("/api/v1/devices/emulator-5554/screenshot")
    assert response.status_code == 400
    assert "Device not connected" in response.text

@pytest.mark.asyncio
async def test_capture_screenshot_nonexistent_device(auth_client: AsyncClient):
    """Test that screenshot endpoint returns 404 when device does not exist."""
    response = await auth_client.post("/api/v1/devices/nonexistent-device-id/screenshot")
    assert response.status_code == 404
    assert "Device not found" in response.text

@pytest.mark.asyncio
async def test_capture_screenshot_unauthenticated_with_connected_device(auth_client: AsyncClient, client: AsyncClient):
    """Test that screenshot endpoint requires authentication even when device is connected."""
    # First connect a device using authenticated client
    await auth_client.post("/api/v1/devices/emulator-5554/connect")
    # Now capture screenshot using unauthenticated client
    response = await client.post("/api/v1/devices/emulator-5554/screenshot")
    assert response.status_code == 401
