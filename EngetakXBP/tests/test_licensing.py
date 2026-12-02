import base64
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import licensing


@pytest.mark.parametrize("token", ["", "invalid", "ENGETAK1.invalid.invalid"])
def test_invalid_license_is_rejected(token):
    with pytest.raises(ValueError):
        licensing.verify_token(token)


def test_license_signature_is_checked_with_ephemeral_authority(monkeypatch):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    monkeypatch.setattr(licensing, "PUBLIC_KEY_BYTES", public)
    payload = json.dumps({"h": "test-host", "iat": 100, "exp": 200, "v": 1}).encode()
    def encode(value):
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode()
    token = "ENGETAK1." + encode(payload) + "." + encode(private.sign(payload))
    assert licensing.verify_token(token)[0]["h"] == "test-host"
    tampered = token.split(".")
    tampered[1] = encode(payload.replace(b"test-host", b"fake-host"))
    with pytest.raises(ValueError, match="Assinatura"):
        licensing.verify_token(".".join(tampered))


def test_license_storage_is_separate_from_next():
    assert licensing._APP_CODE == "EngetakXBP"
    assert "EngetakXBP" in licensing._LIC_PATH