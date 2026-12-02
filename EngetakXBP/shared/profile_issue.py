import argparse
import base64
import json
import os
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

_HERE = os.path.dirname(os.path.abspath(__file__))
_PREFIX = "ENGETAKPROFILE1"


def _b64u(payload: bytes) -> str:
    return base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="json fonte do perfil")
    parser.add_argument("--out", required=True, help="modulo python de saida")
    parser.add_argument("--key", required=True, help="caminho externo da chave privada autorizada")
    args = parser.parse_args()

    if not os.path.isfile(args.key):
        print("[ERRO] Chave privada autorizada nao encontrada.")
        sys.exit(2)

    with open(args.source, "r", encoding="utf-8-sig") as handle:
        profile = json.load(handle)

    # VALIDAR perfil antes de emitir
    try:
        from profile_runtime import _validate_profile
        _validate_profile(profile)
    except Exception as e:
        print(f"[ERRO] Perfil invalido e nao pode ser emitido:")
        print(f"       {type(e).__name__}: {e}")
        sys.exit(1)
    print(f"[OK] Perfil validado")

    with open(args.key, "rb") as handle:
        priv = Ed25519PrivateKey.from_private_bytes(handle.read())

    payload = json.dumps(profile, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = priv.sign(payload)
    token = _PREFIX + "." + _b64u(payload) + "." + _b64u(signature)

    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write("# Perfil assinado da suite EngetakXBP.\n")
        handle.write("# Gerado por profile_issue.py.\n")
        handle.write(f"PROFILE_TOKEN = {token!r}\n")

    print(f"[OK] Perfil validado e emitido em {args.out}")


if __name__ == "__main__":
    main()