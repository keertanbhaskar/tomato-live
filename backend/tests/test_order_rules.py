import time

import pytest

from app.api.payments import verify_signature
from app.core.errors import AppError
from app.services.orders import LEGAL_TRANSITIONS


def test_order_transition_rules_reject_cancel_after_ready() -> None:
    assert "CANCELLED" in LEGAL_TRANSITIONS["PLACED"]
    assert "CANCELLED" in LEGAL_TRANSITIONS["ACCEPTED"]
    assert "CANCELLED" not in LEGAL_TRANSITIONS["READY"]
    assert LEGAL_TRANSITIONS["DELIVERED"] == set()


def test_payment_signature_verification_accepts_matching_secret() -> None:
    raw = b'{"event_id":"evt-1","order_id":"00000000-0000-0000-0000-000000000001","status":"SUCCEEDED","amount_paise":100}'
    timestamp = str(int(time.time()))
    import hashlib
    import hmac

    supplied = hmac.new(
        b"test-secret",
        f"{timestamp}.{raw.decode('utf-8')}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    verify_signature(raw, f"t={timestamp},v1={supplied}", "test-secret", 300)


def test_payment_signature_verification_rejects_wrong_secret() -> None:
    raw = b'{"event_id":"evt-1"}'
    timestamp = str(int(time.time()))
    with pytest.raises(AppError):
        verify_signature(raw, f"t={timestamp},v1=wrong", "test-secret", 300)
