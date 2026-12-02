"""Emite uma licenca EngetakXBP (formato ENGETAK2) para UMA maquina.

Uso (no computador onde esta a chave privada, nunca na maquina do usuario):

    python3 license_issue.py --key /caminho/engetakxbp_license_private.key \
        --machine ABCDE-12345-FGHIJ-67890 --holder "Engetak - Estacao 03"

Opcoes:
    --days N   validade em dias (padrao 365). Use 0 para licenca sem vencimento.
    --out ARQ  grava o token num arquivo em vez de so mostrar na tela.

Requisito: pip install cryptography
A chave privada e o arquivo .key entregue a parte. Ela nao fica no repositorio.
"""
import argparse
import base64
import json
import os
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


PREFIX = "ENGETAK2"
APP = "EngetakXBP"
LIFETIME = 253402214400


def _b64u(payload: bytes) -> str:
    return base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")


def normalize_machine_code(code: str) -> str:
    cleaned = "".join(ch for ch in str(code or "").upper() if ch.isalnum())
    if len(cleaned) != 20:
        raise SystemExit("[ERRO] Codigo da maquina deve ter 20 letras/numeros (ex.: ABCDE-12345-FGHIJ-67890).")
    return "-".join(cleaned[i:i + 5] for i in range(0, 20, 5))


def load_private_key(path: str) -> Ed25519PrivateKey:
    with open(path, "r", encoding="ascii") as handle:
        raw = base64.b64decode(handle.read().strip())
    if len(raw) != 32:
        raise SystemExit("[ERRO] Arquivo de chave privada invalido.")
    return Ed25519PrivateKey.from_private_bytes(raw)


def issue(private_key: Ed25519PrivateKey, machine: str, holder: str, days: int, now: int = None) -> str:
    now = int(time.time()) if now is None else int(now)
    exp = LIFETIME if days == 0 else now + int(days) * 86400
    payload = {"v": 2, "app": APP, "m": normalize_machine_code(machine), "h": holder, "iat": now, "exp": exp}
    payload_bytes = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    signature = private_key.sign(PREFIX.encode("ascii") + b"." + payload_bytes)
    return f"{PREFIX}.{_b64u(payload_bytes)}.{_b64u(signature)}"


def main():
    parser = argparse.ArgumentParser(description="Emite licenca EngetakXBP para uma maquina.")
    parser.add_argument("--key", required=True, help="arquivo da chave privada (engetakxbp_license_private.key)")
    parser.add_argument("--machine", required=True, help="codigo mostrado na tela de ativacao")
    parser.add_argument("--holder", required=True, help="identificacao, ex.: 'Engetak - Estacao 03'")
    parser.add_argument("--days", type=int, default=365, help="validade em dias; 0 = sem vencimento")
    parser.add_argument("--out", help="arquivo de saida (opcional)")
    args = parser.parse_args()

    if not os.path.isfile(args.key):
        raise SystemExit("[ERRO] Chave privada nao encontrada.")
    if args.days < 0:
        raise SystemExit("[ERRO] --days nao pode ser negativo.")
    token = issue(load_private_key(args.key), args.machine, args.holder, args.days)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(token + "\n")
        print(f"Licenca gravada em {args.out}")
    print(token)


if __name__ == "__main__":
    main()
