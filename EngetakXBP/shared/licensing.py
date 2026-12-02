"""Licenca offline da EngetakXBP.

Formato do token (versao 2):

    ENGETAK2.<payload base64url>.<assinatura base64url>

- A assinatura Ed25519 cobre o texto "ENGETAK2." + payload (separacao de dominio:
  um perfil assinado ou uma licenca de outro produto nunca e aceito aqui).
- O payload e um JSON com:
    v    = 2
    app  = "EngetakXBP"            (licenca de outro produto e recusada)
    m    = codigo da maquina       (ver machine_id.py; licenca copiada para outro PC e recusada)
    h    = titular/descricao       (ex.: "Engetak - Estacao 03")
    iat  = emissao (epoch)
    exp  = validade (epoch); >= _LIFETIME_THRESHOLD significa sem vencimento
- A chave publica fica em license_pubkey.py. A chave privada nunca entra no repositorio
  nem no executavel; as licencas sao emitidas com tools/license_issue.py.

Tokens antigos (ENGETAK1, compartilhados com a EngetakNext) nao sao mais aceitos.
"""
import base64
import hashlib
import hmac
import json
import os
import time
import tkinter as tk
from datetime import datetime, timezone

try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    _HAS_CRYPTO = True
except Exception:
    _HAS_CRYPTO = False

try:
    from license_pubkey import PUBLIC_KEY_BYTES
except Exception:
    PUBLIC_KEY_BYTES = b""

from machine_id import get_machine_code, normalize_machine_code

_APP_CODE = "EngetakXBP"
_PREFIX = "ENGETAK2"
_LEGACY_PREFIX = "ENGETAK1"
_TOKEN_VERSION = 2
_CLOCK_SKEW = 300
_ROLLBACK_TOLERANCE = 86400
_LIFETIME_THRESHOLD = 253402214400  # 31/12/9999: licenca sem vencimento
_MAX_TOKEN_LEN = 4096


def _storage_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "Engetak", _APP_CODE)
    os.makedirs(path, exist_ok=True)
    return path


_LIC_PATH = os.path.join(_storage_dir(), f"{_APP_CODE}.lic")
_STATE_PATH = os.path.join(_storage_dir(), f"{_APP_CODE}.state")


def _b64u_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + ("=" * (-len(value) % 4)))


def signed_message(payload_bytes: bytes) -> bytes:
    """Bytes cobertos pela assinatura: prefixo + payload (usado tambem pelo emissor)."""
    return _PREFIX.encode("ascii") + b"." + payload_bytes


def verify_token(token: str, machine_code: str = None):
    """Confere assinatura, produto, maquina e campos. Nao olha o relogio (ver _validate_full)."""
    token = str(token or "").strip()
    if not token or "." not in token:
        raise ValueError("Licenca vazia ou mal formada.")
    if len(token) > _MAX_TOKEN_LEN:
        raise ValueError("Licenca excede o tamanho maximo permitido.")
    parts = token.split(".")
    if len(parts) == 3 and parts[0] == _LEGACY_PREFIX:
        raise ValueError(
            "Esta licenca e do formato antigo (compartilhado com a EngetakNext) e nao vale mais. "
            "Envie o codigo desta maquina para receber uma licenca nova."
        )
    if len(parts) != 3 or parts[0] != _PREFIX:
        raise ValueError(f"Formato invalido. A licenca deve comecar com {_PREFIX}.")

    try:
        payload_bytes = _b64u_decode(parts[1])
        signature = _b64u_decode(parts[2])
    except Exception:
        raise ValueError("Licenca com base64 invalido.")

    if not _HAS_CRYPTO:
        raise ValueError("Biblioteca cryptography nao instalada.")
    if not PUBLIC_KEY_BYTES:
        raise ValueError("Chave publica de licenca nao configurada.")

    try:
        pub = Ed25519PublicKey.from_public_bytes(PUBLIC_KEY_BYTES)
        pub.verify(signature, signed_message(payload_bytes))
    except InvalidSignature:
        raise ValueError("Assinatura da licenca invalida.")
    except Exception as exc:
        raise ValueError(f"Falha ao verificar licenca: {exc}")

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except Exception:
        raise ValueError("Conteudo da licenca invalido.")
    if not isinstance(payload, dict):
        raise ValueError("Conteudo da licenca invalido.")
    for key in ("v", "app", "m", "h", "iat", "exp"):
        if key not in payload:
            raise ValueError(f"Licenca sem campo obrigatorio '{key}'.")
    if int(payload.get("v", 0)) != _TOKEN_VERSION:
        raise ValueError("Versao de licenca nao suportada.")
    if str(payload.get("app")) != _APP_CODE:
        raise ValueError(f"Licenca emitida para outro produto ({payload.get('app')}).")

    expected_machine = normalize_machine_code(machine_code or get_machine_code())
    licensed_machine = normalize_machine_code(payload.get("m"))
    if not licensed_machine or licensed_machine != expected_machine:
        raise ValueError(
            f"Licenca emitida para outra maquina ({payload.get('m')}). "
            f"Codigo desta maquina: {expected_machine}."
        )
    return payload, signature


def _state_key(signature: bytes, machine_code: str) -> bytes:
    return hashlib.sha256(b"engetakxbp-state|" + machine_code.encode("ascii") + b"|" + (signature or b"")).digest()


def _read_state(signature: bytes, machine_code: str):
    if not os.path.exists(_STATE_PATH):
        return None
    try:
        with open(_STATE_PATH, "rb") as handle:
            raw = handle.read()
        body, mac = raw.rsplit(b"|", 1)
        expected = hmac.new(_state_key(signature, machine_code), body, hashlib.sha256).hexdigest().encode("ascii")
        if not hmac.compare_digest(mac, expected):
            return None
        return int(body.decode("ascii"))
    except Exception:
        return None


def _write_state(signature: bytes, machine_code: str, ts: int):
    body = str(int(ts)).encode("ascii")
    mac = hmac.new(_state_key(signature, machine_code), body, hashlib.sha256).hexdigest().encode("ascii")
    tmp = _STATE_PATH + ".tmp"
    try:
        with open(tmp, "wb") as handle:
            handle.write(body + b"|" + mac)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass
        os.replace(tmp, _STATE_PATH)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass


def is_lifetime(payload) -> bool:
    return int(payload.get("exp", 0)) >= _LIFETIME_THRESHOLD


def _validate_full(token: str, now: int = None, machine_code: str = None):
    machine_code = normalize_machine_code(machine_code or get_machine_code())
    payload, signature = verify_token(token, machine_code)
    now = int(time.time()) if now is None else int(now)
    exp = int(payload["exp"])
    iat = int(payload["iat"])

    if now + _CLOCK_SKEW < iat:
        raise ValueError("Relogio do sistema anterior a emissao da licenca.")
    if not is_lifetime(payload) and now > exp:
        exp_str = datetime.fromtimestamp(exp, tz=timezone.utc).strftime("%d/%m/%Y")
        raise ValueError(f"Licenca expirada em {exp_str}. Codigo desta maquina: {machine_code}.")

    if not is_lifetime(payload):
        last_seen = _read_state(signature, machine_code)
        if last_seen is not None and now < last_seen - _ROLLBACK_TOLERANCE:
            raise ValueError("Relogio do sistema foi retrocedido. Licenca bloqueada.")
        _write_state(signature, machine_code, max(now, last_seen or 0))
    days_left = max(0, (exp - now) // 86400)
    return payload, days_left


def _load_saved_token() -> str:
    if not os.path.exists(_LIC_PATH):
        return ""
    try:
        with open(_LIC_PATH, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    except Exception:
        return ""


def _save_token(token: str):
    tmp = _LIC_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(token.strip())
        handle.flush()
        try:
            os.fsync(handle.fileno())
        except OSError:
            pass
    os.replace(tmp, _LIC_PATH)


def _center_window(win, width, height):
    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    x = (sw - width) // 2
    y = (sh - height) // 3
    win.geometry(f"{width}x{height}+{x}+{y}")


def _activation_dialog(parent, last_error: str = ""):
    from colors import ACCENT, ALT, BG, BTN_NEG, ERR, FG, MUTED, OK_CLR, ROW

    result = {"token": None}
    machine_code = get_machine_code()
    is_root = parent is None
    dlg = tk.Tk() if is_root else tk.Toplevel(parent)
    dlg.title("Ativacao - EngetakXBP")
    dlg.configure(bg=BG)
    dlg.resizable(False, False)
    _center_window(dlg, 700, 440)

    tk.Label(dlg, text="ENGETAK XBP", bg=BG, fg=ACCENT, font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=24, pady=(22, 6))
    tk.Label(
        dlg,
        text="1. Envie o codigo desta maquina para a Engetak.  2. Cole abaixo a licenca recebida.",
        bg=BG, fg=FG, font=("Segoe UI", 10),
    ).pack(anchor="w", padx=24)

    code_row = tk.Frame(dlg, bg=BG)
    code_row.pack(fill="x", padx=24, pady=(12, 0))
    tk.Label(code_row, text="Codigo da maquina:", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
    code_entry = tk.Entry(code_row, bg=ALT, fg=FG, relief="flat", font=("Consolas", 11, "bold"), width=26)
    code_entry.insert(0, machine_code)
    code_entry.config(state="readonly", readonlybackground=ALT)
    code_entry.pack(side="left", padx=(8, 8))

    def _copy_code():
        dlg.clipboard_clear()
        dlg.clipboard_append(machine_code)
        status.config(text="Codigo copiado.", fg=OK_CLR)

    tk.Button(code_row, text="Copiar", command=_copy_code, bg=BTN_NEG, fg=FG, relief="flat", padx=12, pady=2).pack(side="left")

    if last_error:
        tk.Label(dlg, text=last_error, bg=BG, fg=ERR, font=("Segoe UI", 9), justify="left", wraplength=650).pack(anchor="w", padx=24, pady=(10, 0))

    txt = tk.Text(dlg, height=8, bg=ROW, fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 9))
    txt.pack(fill="both", expand=True, padx=24, pady=14)

    footer = tk.Frame(dlg, bg=BG)
    footer.pack(fill="x", padx=24, pady=(0, 22))

    status = tk.Label(footer, text="Licenca obrigatoria para operar.", bg=BG, fg=MUTED, font=("Segoe UI", 9))
    status.pack(side="left")

    def _activate():
        token = txt.get("1.0", "end").strip()
        try:
            payload, _days = _validate_full(token)
            _save_token(token)
            result["token"] = token
            status.config(text=f"Licenca valida para {payload.get('h', '')}", fg=OK_CLR)
            dlg.destroy()
        except Exception as exc:
            status.config(text=str(exc), fg=ERR, wraplength=480, justify="left")

    tk.Button(footer, text="Cancelar", command=dlg.destroy, bg=BTN_NEG, fg=FG, relief="flat", padx=16, pady=6).pack(side="right")
    tk.Button(footer, text="Ativar", command=_activate, bg=ACCENT, fg=BG, relief="flat", padx=16, pady=6).pack(side="right", padx=(0, 8))

    dlg.grab_set()
    dlg.focus_force()
    if is_root:
        dlg.mainloop()
    else:
        parent.wait_window(dlg)
    return result["token"]


def require_license(parent=None):
    token = _load_saved_token()
    last_error = ""

    if token:
        try:
            return _validate_full(token)
        except Exception as exc:
            last_error = str(exc)

    token = _activation_dialog(parent, last_error)
    if not token:
        raise SystemExit(1)
    return _validate_full(token)


def format_status(payload, days_left):
    from colors import ACCENT, FG, OK_CLR, WARN

    exp = int(payload.get("exp", 0))
    holder = str(payload.get("h", ""))
    if exp >= _LIFETIME_THRESHOLD:
        return (f"Licenca sem vencimento - {holder}", ACCENT)
    exp_str = datetime.fromtimestamp(exp, tz=timezone.utc).strftime("%d/%m/%Y")
    if days_left <= 15:
        return (f"Licenca: {holder} | expira em {exp_str}", WARN)
    return (f"Licenca: {holder} | valida ate {exp_str}", OK_CLR if days_left <= 30 else FG)
