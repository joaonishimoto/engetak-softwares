import base64
import copy
import json
import math
import threading

try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    _HAS_CRYPTO = True
except Exception:
    _HAS_CRYPTO = False

try:
    from profile_pubkey import PUBLIC_KEY_BYTES
except Exception:
    PUBLIC_KEY_BYTES = b""

try:
    from profile_data import PROFILE_TOKEN
except Exception:
    PROFILE_TOKEN = ""

_PREFIX = "ENGETAKPROFILE1"
_CACHE = None
_CACHE_LOCK = threading.RLock()  # Reentrant lock para thread-safety


class ProfileError(RuntimeError):
    pass


def _b64u_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + ("=" * (-len(value) % 4)))


def _validate_profile(profile: dict):
    if int(profile.get("profile_version", 0)) != 1:
        raise ProfileError("Versao de perfil nao suportada.")
    if str(profile.get("suite", "")).strip() != "EngetakXBP":
        raise ProfileError("Perfil nao pertence a suite EngetakXBP.")

    cfg = profile.get("parameter_3d")
    if not isinstance(cfg, dict):
        raise ProfileError("Perfil sem secao parameter_3d.")
    if not cfg.get("database_key_field"):
        raise ProfileError("Perfil 3D sem database_key_field.")

    document_rules = cfg.get("document_rules")
    if not isinstance(document_rules, dict):
        raise ProfileError("Perfil 3D sem document_rules.")
    if str(document_rules.get("required_extension", "")).lower() != ".catproduct":
        raise ProfileError("Perfil 3D com required_extension invalido.")

    columns = cfg.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ProfileError("Perfil 3D sem colunas configuradas.")
    for idx, column in enumerate(columns, 1):
        if not str(column.get("param_name", "")).strip():
            raise ProfileError(f"Coluna 3D #{idx} sem param_name.")
        if not str(column.get("header", "")).strip():
            raise ProfileError(f"Coluna 3D #{idx} sem header.")
        if int(column.get("ctype", 1)) not in (0, 1, 2):
            raise ProfileError(f"Coluna 3D #{idx} com ctype invalido.")

    cfg2d = profile.get("format_2d")
    if not isinstance(cfg2d, dict):
        raise ProfileError("Perfil sem secao format_2d.")

    coordinates = cfg2d.get("component_coordinates")
    if not isinstance(coordinates, dict):
        raise ProfileError("Perfil XBP sem component_coordinates.")
    def validate_position(position):
        return (isinstance(position, list) and len(position) == 2
                and all(type(value) in (int, float) and math.isfinite(value) for value in position))
    for family, required in (("roughness", ("A0", "A1", "A2", "A3")),
                             ("surface", ("A0", "A1", "A2", "A3")),
                             ("fix_mov", ("A0", "A1"))):
        positions = coordinates.get(family)
        if not isinstance(positions, dict) or any(name not in positions for name in required):
            raise ProfileError(f"Coordenadas obrigatorias ausentes: {family}.")
        if any(not validate_position(position) for position in positions.values()):
            raise ProfileError(f"Coordenadas invalidas: {family}.")
    for plate in ("plate_d", "plate_s"):
        if not validate_position(coordinates.get(plate)):
            raise ProfileError(f"Coordenada invalida: {plate}.")

    doc_rules = cfg2d.get("document_rules")
    if not isinstance(doc_rules, dict):
        raise ProfileError("Perfil 2D sem document_rules.")
    if str(doc_rules.get("required_extension", "")).lower() != ".catdrawing":
        raise ProfileError("Perfil 2D com required_extension invalido.")

    target_component = str(cfg2d.get("target_component", "")).strip()
    component_mappings = cfg2d.get("component_mappings")
    if not target_component and not isinstance(component_mappings, list):
        raise ProfileError("Perfil 2D sem target_component nem component_mappings.")

    write_view_order = cfg2d.get("write_view_order")
    if not isinstance(write_view_order, list) or not write_view_order:
        raise ProfileError("Perfil 2D sem write_view_order configurado.")
    for idx, view_name in enumerate(write_view_order, 1):
        if not str(view_name).strip():
            raise ProfileError(f"Perfil 2D write_view_order #{idx} invalido.")

    scale_view_name = str(cfg2d.get("scale_view_name", "")).strip()
    if not scale_view_name:
        raise ProfileError("Perfil 2D sem scale_view_name.")

    sheet_processing = cfg2d.get("sheet_processing")
    if not isinstance(sheet_processing, dict):
        raise ProfileError("Perfil 2D sem sheet_processing.")
    ignored_names = sheet_processing.get("ignored_sheet_names")
    if not isinstance(ignored_names, list):
        raise ProfileError("Perfil 2D sem ignored_sheet_names.")

    field_mappings = cfg2d.get("field_mappings")
    if component_mappings is None and (not isinstance(field_mappings, list) or not field_mappings):
        raise ProfileError("Perfil 2D sem field_mappings nem component_mappings configurado.")
    if field_mappings is not None:
        for idx, item in enumerate(field_mappings, 1):
            if not str(item.get("property", "")).strip():
                raise ProfileError(f"Perfil 2D field_mappings #{idx} sem property.")
            source = item.get("source")
            if not isinstance(source, dict):
                raise ProfileError(f"Perfil 2D field_mappings #{idx} sem source.")
            source_type = str(source.get("type", "")).strip()
            if source_type not in ("param", "compose", "date_now", "front_view_scale"):
                raise ProfileError(f"Perfil 2D field_mappings #{idx} com source.type invalido.")
            if source_type == "param" and not str(source.get("param", "")).strip():
                raise ProfileError(f"Perfil 2D field_mappings #{idx} param ausente.")
            if source_type == "compose":
                params = source.get("params")
                if not isinstance(params, list) or len(params) < 2:
                    raise ProfileError(f"Perfil 2D field_mappings #{idx} compose.params invalido.")
                for p_idx, param_name in enumerate(params, 1):
                    if not str(param_name).strip():
                        raise ProfileError(f"Perfil 2D field_mappings #{idx} compose.params #{p_idx} invalido.")


def _verify_token(token: str) -> dict:
    if not token:
        raise ProfileError("Perfil assinado nao encontrado.")
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != _PREFIX:
        raise ProfileError("Formato de perfil invalido.")
    if not _HAS_CRYPTO:
        raise ProfileError("Biblioteca cryptography nao instalada.")
    if not PUBLIC_KEY_BYTES:
        raise ProfileError("Chave publica do perfil nao configurada.")

    try:
        payload_bytes = _b64u_decode(parts[1])
        signature = _b64u_decode(parts[2])
    except Exception as exc:
        raise ProfileError(f"Perfil com base64 invalido: {exc}")

    try:
        pub = Ed25519PublicKey.from_public_bytes(PUBLIC_KEY_BYTES)
        pub.verify(signature, payload_bytes)
    except InvalidSignature:
        raise ProfileError("Assinatura do perfil invalida.")
    except Exception as exc:
        raise ProfileError(f"Falha ao verificar perfil: {exc}")

    try:
        profile = json.loads(payload_bytes.decode("utf-8"))
    except Exception as exc:
        raise ProfileError(f"Perfil nao e um JSON valido: {exc}")

    _validate_profile(profile)
    return profile


def get_profile() -> dict:
    global _CACHE
    with _CACHE_LOCK:
        if _CACHE is None:
            _CACHE = _verify_token(PROFILE_TOKEN)
        # Retorna copia profunda para evitar mutacao acidental do cache
        return copy.deepcopy(_CACHE)


def get_profile_info() -> dict:
    profile = get_profile()
    return {
        "profile_id": profile.get("profile_id", ""),
        "customer": profile.get("customer", ""),
        "project": profile.get("project", ""),
        "issued_by": profile.get("issued_by", ""),
        "notes": profile.get("notes", ""),
    }


def get_parameter_3d_config() -> dict:
    return dict(get_profile().get("parameter_3d", {}))


def get_format_2d_config() -> dict:
    return dict(get_profile().get("format_2d", {}))