import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.normpath(os.path.join(_HERE, ".."))
_FROZEN_DIR = getattr(sys, "_MEIPASS", None)


def _candidate_paths(filename: str):
    candidates = []
    if _FROZEN_DIR:
        candidates.append(os.path.join(_FROZEN_DIR, "company_standard", filename))
    candidates.append(os.path.join(_ROOT, "company_standard", filename))
    return [os.path.normpath(path) for path in candidates]


def load_company_standard(filename: str = "parameters_3d.json") -> dict:
    for path in _candidate_paths(filename):
        if os.path.exists(path):
            # utf-8-sig aceita tanto UTF-8 puro quanto UTF-8 com BOM
            try:
                with open(path, "r", encoding="utf-8-sig") as handle:
                    return json.load(handle)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Arquivo '{filename}' com formato invalido. "
                    f"Verifique se o JSON esta correto. Detalhe: {exc}"
                ) from exc
    raise FileNotFoundError(
        f"Arquivo de padrao corporativo '{filename}' nao encontrado.\n"
        f"Esperado em: company_standard/{filename}"
    )


def surface_label(value: str, standard: dict) -> str:
    value = str(value or "").strip()
    for component, label in standard.get("surface_treatments", {}).items():
        if value.casefold() in (component.casefold(), label.casefold()):
            return label
    return value


def surface_component(value: str, standard: dict):
    label = surface_label(value, standard)
    return next((component for component, text in standard.get("surface_treatments", {}).items()
                 if label == text), None)


def welded_surface(current: str, fix_mov: str, previous_auto=None) -> str:
    current = str(current or "").strip()
    if current and current != previous_auto:
        return current
    return {"FIX": "BRANCO RAL 9010", "MOV": "LARANJA RAL 2004"}.get(fix_mov, current)