import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations import msg91


class FakeResponse:
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self.body = body

    def json(self):
        return self.body


class FakeAsyncClient:
    response = FakeResponse(200, {"type": "success", "message": "ok"})
    calls = []

    def __init__(self, **_kwargs):
        self.__class__.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def request(self, method, url, **kwargs):
        self.__class__.calls.append((method, url, kwargs))
        return self.__class__.response


@pytest.fixture
def fake_msg91_client(monkeypatch):
    monkeypatch.setattr(msg91.httpx, "AsyncClient", FakeAsyncClient)
    FakeAsyncClient.response = FakeResponse(200, {"type": "success", "message": "ok"})
    FakeAsyncClient.calls = []
    return FakeAsyncClient


@pytest.mark.asyncio
async def test_send_otp_uses_msg91_template_and_keeps_key_in_header(fake_msg91_client):
    settings = Settings(msg91_auth_key="test-auth-key", msg91_template_id="template-1")

    await msg91.send_otp("+919876543210", settings)

    method, url, kwargs = fake_msg91_client.calls[0]
    assert method == "POST"
    assert url == msg91.MSG91_OTP_URL
    assert kwargs["headers"] == {"authkey": "test-auth-key"}
    assert kwargs["json"] == {
        "template_id": "template-1",
        "mobile": "919876543210",
        "otp_length": 6,
        "otp_expiry": 5,
    }


@pytest.mark.asyncio
async def test_verify_otp_rejects_provider_error(fake_msg91_client):
    settings = Settings(msg91_auth_key="test-auth-key", msg91_template_id="template-1")
    fake_msg91_client.response = FakeResponse(200, {"type": "error", "message": "invalid"})

    with pytest.raises(AppError) as caught:
        await msg91.verify_otp("+919876543210", "123456", settings)

    assert caught.value.status_code == 422
    assert caught.value.code == "invalid_otp"


@pytest.mark.asyncio
async def test_otp_calls_fail_explicitly_without_msg91_configuration(fake_msg91_client):
    with pytest.raises(AppError) as caught:
        await msg91.send_otp("+919876543210", Settings())

    assert caught.value.status_code == 503
    assert fake_msg91_client.calls == []
