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

_APP_CODE = "EngetakXBP"
_CLOCK_SKEW = 300
_ROLLBACK_TOLERANCE = 86400
_LIFETIME_THRESHOLD = 253402214400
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


def verify_token(token: str):
    if not token or "." not in token:
        raise ValueError("Token vazio ou mal formado.")
    token = token.strip()
    if len(token) > _MAX_TOKEN_LEN:
        raise ValueError("Token excede o tamanho maximo permitido.")
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != "ENGETAK1":
        raise ValueError("Formato invalido. Use ENGETAK1.<payload>.<sig>.")

    try:
        payload_bytes = _b64u_decode(parts[1])
        signature = _b64u_decode(parts[2])
    except Exception:
        raise ValueError("Token com base64 invalido.")

    if not _HAS_CRYPTO:
        raise ValueError("Biblioteca cryptography nao instalada.")
    if not PUBLIC_KEY_BYTES:
        raise ValueError("Chave publica nao configurada para a suite.")

    try:
        pub = Ed25519PublicKey.from_public_bytes(PUBLIC_KEY_BYTES)
        pub.verify(signature, payload_bytes)
    except InvalidSignature:
        raise ValueError("Assinatura da licenca invalida.")
    except Exception as exc:
        raise ValueError(f"Falha ao verificar licenca: {exc}")

    payload = json.loads(payload_bytes.decode("utf-8"))
    for key in ("h", "iat", "exp", "v"):
        if key not in payload:
            raise ValueError(f"Token sem campo obrigatorio '{key}'.")
    if int(payload.get("v", 0)) != 1:
        raise ValueError("Versao de token nao suportada.")
    return payload, signature


def _state_key(signature: bytes) -> bytes:
    return signature[:16] if signature else (b"\x00" * 16)


def _read_state(signature: bytes):
    if not os.path.exists(_STATE_PATH):
        return None
    try:
        with open(_STATE_PATH, "rb") as handle:
            raw = handle.read()
        body, mac = raw.rsplit(b"|", 1)
        expected = hmac.new(_state_key(signature), body, hashlib.sha256).hexdigest().encode("ascii")
        if not hmac.compare_digest(mac, expected):
            return None
        return int(body.decode("ascii"))
    except Exception:
        return None


def _write_state(signature: bytes, ts: int):
    body = str(int(ts)).encode("ascii")
    mac = hmac.new(_state_key(signature), body, hashlib.sha256).hexdigest().encode("ascii")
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


def _validate_full(token: str):
    payload, signature = verify_token(token)
    now = int(time.time())
    exp = int(payload["exp"])
    iat = int(payload["iat"])

    if now + _CLOCK_SKEW < iat:
        raise ValueError("Relogio do sistema anterior a emissao da licenca.")
    if now > exp:
        raise ValueError("Licenca expirada.")

    last_seen = _read_state(signature)
    if last_seen is not None and now < last_seen - _ROLLBACK_TOLERANCE:
        raise ValueError("Relogio do sistema foi retrocedido. Licenca bloqueada.")

    _write_state(signature, max(now, last_seen or 0))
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
    from colors import ACCENT, BG, BTN_NEG, ERR, FG, MUTED, OK_CLR, ROW

    result = {"token": None}
    is_root = parent is None
    dlg = tk.Tk() if is_root else tk.Toplevel(parent)
    dlg.title("Ativacao - EngetakXBP")
    dlg.configure(bg=BG)
    dlg.resizable(False, False)
    _center_window(dlg, 680, 360)

    tk.Label(dlg, text="ENGETAK XBP", bg=BG, fg=ACCENT, font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=24, pady=(22, 6))
    tk.Label(dlg, text="Insira a licenca da suite para continuar.", bg=BG, fg=FG, font=("Segoe UI", 10)).pack(anchor="w", padx=24)

    if last_error:
        tk.Label(dlg, text=last_error, bg=BG, fg=ERR, font=("Segoe UI", 9), justify="left", wraplength=620).pack(anchor="w", padx=24, pady=(10, 0))

    txt = tk.Text(dlg, height=9, bg=ROW, fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 9))
    txt.pack(fill="both", expand=True, padx=24, pady=18)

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
            status.config(text=str(exc), fg=ERR)

    tk.Button(footer, text="Cancelar", command=dlg.destroy, bg=BTN_NEG, fg=FG, relief="flat", padx=16, pady=6).pack(side="right")
    tk.Button(footer, text="Ativar", command=_activate, bg=ACCENT, fg=BG, relief="flat", padx=16, pady=6).pack(side="right", padx=(0, 8))

    dlg.grab_set()
    dlg.focus_force()
    dlg.mainloop()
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
        return (f"Licenca vitalicia - {holder}", ACCENT)
    exp_str = datetime.fromtimestamp(exp, tz=timezone.utc).strftime("%d/%m/%Y")
    if days_left <= 3:
        return (f"Licenca: {holder} | expira em {exp_str}", WARN)
    return (f"Licenca: {holder} | valida ate {exp_str}", OK_CLR if days_left <= 30 else FG)