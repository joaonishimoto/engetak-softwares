import base64
import importlib.util
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import licensing
import machine_id

MACHINE = "ABCDE-12345-FGHIJ-67890"
OTHER_MACHINE = "ZZZZZ-12345-FGHIJ-67890"
NOW = 1_800_000_000

_spec = importlib.util.spec_from_file_location(
    "license_issue", Path(__file__).resolve().parents[1] / "tools" / "license_issue.py"
)
license_issue = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(license_issue)


def _b64u(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


@pytest.fixture
def authority(monkeypatch, tmp_path):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    monkeypatch.setattr(licensing, "PUBLIC_KEY_BYTES", public)
    monkeypatch.setattr(licensing, "_STATE_PATH", str(tmp_path / "EngetakXBP.state"))
    monkeypatch.setattr(licensing, "get_machine_code", lambda: MACHINE)
    return private


def _raw_token(private, payload, prefix="ENGETAK2", sign_prefix=True):
    payload_bytes = json.dumps(payload).encode()
    message = (prefix.encode() + b"." + payload_bytes) if sign_prefix else payload_bytes
    return f"{prefix}.{_b64u(payload_bytes)}.{_b64u(private.sign(message))}"


def _payload(**overrides):
    payload = {"v": 2, "app": "EngetakXBP", "m": MACHINE, "h": "Estacao 01", "iat": NOW - 10, "exp": NOW + 86400 * 30}
    payload.update(overrides)
    return payload


@pytest.mark.parametrize("token", ["", "invalid", "ENGETAK2.invalid.invalid"])
def test_invalid_license_is_rejected(token):
    with pytest.raises(ValueError):
        licensing.verify_token(token, MACHINE)


def test_issued_license_is_accepted_on_its_machine(authority):
    token = license_issue.issue(authority, MACHINE.lower().replace("-", ""), "Estacao 01", 30, now=NOW)
    payload, days = licensing._validate_full(token, now=NOW)
    assert payload["h"] == "Estacao 01"
    assert payload["m"] == MACHINE
    assert days == 30


def test_license_is_bound_to_machine(authority):
    token = license_issue.issue(authority, OTHER_MACHINE, "Outra", 30, now=NOW)
    with pytest.raises(ValueError, match="outra maquina"):
        licensing._validate_full(token, now=NOW)


def test_license_from_other_product_is_rejected(authority):
    token = _raw_token(authority, _payload(app="EngetakNext"))
    with pytest.raises(ValueError, match="outro produto"):
        licensing._validate_full(token, now=NOW)


def test_legacy_engetak1_token_is_rejected_with_clear_message(authority):
    token = _raw_token(authority, {"h": "x", "iat": 1, "exp": NOW * 2, "v": 1}, prefix="ENGETAK1", sign_prefix=False)
    with pytest.raises(ValueError, match="formato antigo"):
        licensing._validate_full(token, now=NOW)


def test_signature_must_cover_prefix(authority):
    token = _raw_token(authority, _payload(), sign_prefix=False)
    with pytest.raises(ValueError, match="Assinatura"):
        licensing._validate_full(token, now=NOW)


def test_tampered_payload_is_rejected(authority):
    token = license_issue.issue(authority, MACHINE, "Estacao 01", 30, now=NOW)
    parts = token.split(".")
    data = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    data["exp"] = NOW + 86400 * 9999
    parts[1] = _b64u(json.dumps(data).encode())
    with pytest.raises(ValueError, match="Assinatura"):
        licensing._validate_full(".".join(parts), now=NOW)


def test_expired_license_shows_machine_code(authority):
    token = license_issue.issue(authority, MACHINE, "Estacao 01", 1, now=NOW)
    with pytest.raises(ValueError, match=f"expirada.*{MACHINE}"):
        licensing._validate_full(token, now=NOW + 86400 * 2)


def test_lifetime_license_never_expires(authority):
    token = license_issue.issue(authority, MACHINE, "Estacao 01", 0, now=NOW)
    payload, _days = licensing._validate_full(token, now=NOW + 86400 * 3650)
    assert licensing.is_lifetime(payload)


def test_clock_rollback_is_blocked(authority):
    token = license_issue.issue(authority, MACHINE, "Estacao 01", 30, now=NOW)
    licensing._validate_full(token, now=NOW + 86400 * 5)
    with pytest.raises(ValueError, match="retrocedido"):
        licensing._validate_full(token, now=NOW + 86400 * 2)


def test_missing_fields_are_rejected(authority):
    payload = _payload()
    del payload["m"]
    with pytest.raises(ValueError, match="'m'"):
        licensing._validate_full(_raw_token(authority, payload), now=NOW)


def test_machine_code_format_is_stable():
    code = machine_id.format_machine_code("win:1234")
    assert code == machine_id.format_machine_code("win:1234")
    assert len(code) == 23 and code.count("-") == 3
    assert machine_id.normalize_machine_code(code.replace("-", "").lower()) == code
    assert machine_id.normalize_machine_code("curto") == ""


def test_license_storage_is_separate_from_next():
    assert licensing._APP_CODE == "EngetakXBP"
    assert "EngetakXBP" in licensing._LIC_PATH


def test_license_and_profile_use_different_authorities():
    import license_pubkey
    import profile_pubkey
    assert license_pubkey.PUBLIC_KEY_BYTES != profile_pubkey.PUBLIC_KEY_BYTES
