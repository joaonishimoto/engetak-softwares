"""Codigo da maquina usado para atrelar a licenca da EngetakXBP a um computador.

O codigo e derivado do MachineGuid do Windows (gerado na instalacao do sistema)
e passa por SHA-256, entao nao expoe o identificador original. Formato:
XXXXX-XXXXX-XXXXX-XXXXX (20 caracteres hexadecimais em maiusculas).
"""
import hashlib
import platform
import uuid

_SALT = "ENGETAK-XBP-MACHINE-1|"


def _windows_machine_guid() -> str:
    try:
        import winreg
    except ImportError:
        return ""
    for flags in (winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0), winreg.KEY_READ):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, flags) as key:
                value, _kind = winreg.QueryValueEx(key, "MachineGuid")
                text = str(value or "").strip()
                if text:
                    return text
        except OSError:
            continue
    return ""


def _raw_machine_identity() -> str:
    guid = _windows_machine_guid()
    if guid:
        return "win:" + guid.lower()
    # Fora do Windows (desenvolvimento/testes): MAC + nome do computador.
    return f"node:{uuid.getnode():012x}:{platform.node().lower()}"


def format_machine_code(raw_identity: str) -> str:
    digest = hashlib.sha256((_SALT + raw_identity).encode("utf-8")).hexdigest()[:20].upper()
    return "-".join(digest[i:i + 5] for i in range(0, 20, 5))


def normalize_machine_code(code: str) -> str:
    cleaned = "".join(ch for ch in str(code or "").upper() if ch.isalnum())
    if len(cleaned) != 20:
        return ""
    return "-".join(cleaned[i:i + 5] for i in range(0, 20, 5))


def get_machine_code() -> str:
    return format_machine_code(_raw_machine_identity())
