import base64
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import profile_runtime


def source_profile():
    path = Path(__file__).resolve().parents[1] / "shared" / "profile_source.json"
    return json.loads(path.read_text(encoding="utf-8-sig"))


def test_xbp_schema_and_identity():
    profile = source_profile()
    profile_runtime._validate_profile(profile)
    profile["suite"] = "EngetakNext"
    with pytest.raises(profile_runtime.ProfileError):
        profile_runtime._validate_profile(profile)


def test_signed_profile_and_tampering(monkeypatch):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    monkeypatch.setattr(profile_runtime, "PUBLIC_KEY_BYTES", public)
    payload = json.dumps(source_profile()).encode()
    def encode(value):
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode()
    token = "ENGETAKPROFILE1." + encode(payload) + "." + encode(private.sign(payload))
    assert profile_runtime._verify_token(token)["suite"] == "EngetakXBP"
    altered = token.split(".")
    altered[1] = encode(payload.replace(b"EngetakXBP", b"EngetakBad"))
    with pytest.raises(profile_runtime.ProfileError):
        profile_runtime._verify_token(".".join(altered))


def test_missing_profile_fails_closed():
    with pytest.raises(profile_runtime.ProfileError):
        profile_runtime._verify_token("")


def test_launcher_is_blocked_before_license_when_profile_is_missing(monkeypatch):
    from unittest.mock import Mock
    import app
    def missing():
        raise profile_runtime.ProfileError("Perfil assinado nao encontrado.")
    monkeypatch.setattr(app, "get_profile", missing)
    activation = Mock()
    error = Mock()
    monkeypatch.setattr(app.licensing, "require_license", activation)
    monkeypatch.setattr(app.messagebox, "showerror", error)
    app.main()
    activation.assert_not_called()
    error.assert_called_once()


def test_launcher_contains_only_two_modules(monkeypatch):
    from types import SimpleNamespace
    import app
    options = []
    monkeypatch.setattr(app, "get_profile", lambda: source_profile())
    monkeypatch.setattr(app.licensing, "require_license", lambda parent: ({}, 1))
    def chooser(payload, days, **kwargs):
        options.extend(kwargs["options"])
        return SimpleNamespace(mainloop=lambda: None)
    monkeypatch.setattr(app, "SoftwareChooserApp", chooser)
    app.main()
    assert [option["title"] for option in options] == ["PARAMETROS 3D", "FORMATOS 2D"]


@pytest.mark.parametrize("position", [None, [980], [True, 70], [float("inf"), 70]])
def test_invalid_coordinates_are_rejected_before_profile_is_issued(position):
    profile = source_profile()
    profile["format_2d"]["component_coordinates"]["surface"]["A0"] = position
    with pytest.raises(profile_runtime.ProfileError, match="Coordenadas"):
        profile_runtime._validate_profile(profile)


def test_native_launcher_has_xbp_title(monkeypatch):
    from windows.software_chooser import SoftwareChooserApp
    import licensing
    monkeypatch.setattr(licensing, "format_status", lambda payload, days: ("Teste", "white"))
    window = SoftwareChooserApp({}, 1, [])
    try:
        window.withdraw()
        window.update_idletasks()
        assert window.title().startswith("ENGETAK XBP")
    finally:
        window.destroy()


def _profile_with_field_mappings(field_mappings):
    import json
    from pathlib import Path
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    profile["format_2d"]["field_mappings"] = field_mappings
    return profile


def test_every_field_mapping_is_validated_not_only_the_last():
    import pytest
    import profile_runtime
    bad_first = [
        {"property": "a", "source": {"type": "invalido"}},
        {"property": "b", "source": {"type": "param", "param": "-X"}},
    ]
    with pytest.raises(profile_runtime.ProfileError, match="#1 com source.type invalido"):
        profile_runtime._validate_profile(_profile_with_field_mappings(bad_first))


def test_empty_field_mappings_with_component_mappings_is_accepted():
    import profile_runtime
    profile_runtime._validate_profile(_profile_with_field_mappings([]))


def test_profile_copy_is_deep():
    import profile_runtime
    profile = profile_runtime.get_profile()
    profile["format_2d"]["scale_view_name"] = "alterado"
    assert profile_runtime.get_profile()["format_2d"]["scale_view_name"] != "alterado"
