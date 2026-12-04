import copy
import datetime
import json
import os
import re
import sys
import tempfile
import logging
import tkinter as tk
from version import APP_VERSION
from tkinter import messagebox, scrolledtext, ttk

try:
    import win32com.client as win32
    HAS_COM = True
except ImportError:
    HAS_COM = False
    win32 = None

_HERE = os.path.dirname(os.path.abspath(__file__))
_FROZEN_DIR = getattr(sys, "_MEIPASS", None)
for _path in (
    _FROZEN_DIR,
    _HERE,
    os.path.normpath(os.path.join(_HERE, "..")),
    os.path.normpath(os.path.join(_HERE, "..", "shared")),
):
    if _path and _path not in sys.path:
        sys.path.insert(0, _path)

from colors import ACCENT, ALT, BG, BTN_NEG, ERR, FG, MUTED, OK_CLR, ROW, WARN
import licensing
from profile_runtime import ProfileError, get_format_2d_config, get_parameter_3d_config
from standard_loader import load_company_standard, surface_component
from xbp_naming import GROUP_SOURCES, NAME_SOURCES, parse_xbp_name, resolve_name, sheet_name_problem

# Tipo de projeto definido pelo usuario para a execucao atual (None = usar configuracao)
_RUNTIME_PROJECT_TYPE: str = ""


class ProjectTypeDialog(tk.Toplevel):
    """Dialog modal que pede ao usuario o tipo de projeto (281) antes de processar."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Tipo de Projeto")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result: str = ""

        self._build()
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _e: self._cancel())

    def _build(self):
        pad = tk.Frame(self, bg=BG, padx=24, pady=20)
        pad.pack(fill="both", expand=True)

        tk.Label(
            pad, text="TIPO DE PROJETO",
            bg=BG, fg=ACCENT, font=("Segoe UI", 12, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            pad, text="Selecione o tipo do drawing ativo:",
            bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w",
        ).pack(fill="x", pady=(4, 18))

        btns = tk.Frame(pad, bg=BG)
        btns.pack(fill="x")

        def _mk(text, value):
            b = tk.Button(
                btns, text=text, width=10,
                command=lambda: self._select(value),
                bg=BTN_NEG, fg=FG, relief="flat",
                font=("Segoe UI", 11, "bold"),
                padx=16, pady=14, cursor="hand2",
            )
            b.pack(side="left", padx=(0, 10))
            b.bind("<Enter>", lambda _e: b.config(bg=ACCENT, fg=BG))
            b.bind("<Leave>", lambda _e: b.config(bg=BTN_NEG, fg=FG))
            return b

        _mk("281", "281")

        self.bind("<Key-1>", lambda _e: self._select("281"))

    def _select(self, value: str):
        self.result = value
        self.destroy()

    def _cancel(self):
        self.result = ""
        self.destroy()

    @classmethod
    def ask(cls, parent) -> str:
        """Mostra o dialog e retorna '281' ou '' se cancelado."""
        dlg = cls(parent)
        parent.wait_window(dlg)
        return dlg.result

_SETTINGS_DEFAULTS = {
    "project_type": "XBP",
    "project": "PROGETTO/PROJECT/PROJETO: FIAT",
    "line": "LINEA/LINE/LINHA: FIANCATA",
    "model": "XBP - 281",
    "date": "15.11.2026",
    "date_rev": "15.11.2026",
    "plate_d": "FDA",
    "plate_z": "OSS",
    "plate_s": "FSA",
}


_SETTINGS = dict(_SETTINGS_DEFAULTS)


class SettingsError(ValueError):
    """Erro no arquivo de configuracoes do usuario (nao no perfil assinado)."""


def _get_setting(key: str, default: str = "") -> str:
    """Retorna valor de configuracao ou o default fornecido."""
    val = str(_SETTINGS.get(key, "")).strip()
    return val if val else default


def reload_settings():
    global _SETTINGS
    _SETTINGS = dict(_SETTINGS_DEFAULTS)
    _SETTINGS.update(load_company_standard("format_2d_settings.json"))
    path = _settings_path()
    if not os.path.isfile(path) and os.path.isfile(_legacy_settings_path()):
        path = _legacy_settings_path()
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8-sig") as handle:
                values = json.load(handle)
        except ValueError as exc:
            raise SettingsError(f"Arquivo de configuracoes com JSON invalido ({path}): {exc}") from exc
        if not isinstance(values, dict):
            raise SettingsError(f"Configuracoes XBP devem ser um objeto JSON ({path}).")
        _SETTINGS.update({key: str(value) for key, value in values.items() if key in _SETTINGS_DEFAULTS})


_LOGGER = logging.getLogger("engetakxbp.formatos2d")
_SETTINGS_FILE = "engetakxbp_settings.json"


def _legacy_settings_path():
    """Local antigo (ao lado do .exe), lido apenas para migrar configuracoes existentes."""
    root = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(_HERE)
    return os.path.join(root, _SETTINGS_FILE)


def _settings_path():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "Engetak", "EngetakXBP")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, _SETTINGS_FILE)


def save_settings(values):
    settings = dict(_SETTINGS)
    settings.update({key: str(value).strip() for key, value in values.items() if key in _SETTINGS_DEFAULTS})
    for key in ("date", "date_rev"):
        if settings[key]:
            try:
                datetime.datetime.strptime(settings[key], "%d.%m.%Y")
            except ValueError:
                label = "Data" if key == "date" else "Revisao"
                raise ValueError(f"{label} invalida: '{settings[key]}'. Use DD.MM.AAAA, por exemplo 15.11.2026.") from None
    settings["project_type"] = "XBP"
    descriptor, temporary = tempfile.mkstemp(dir=os.path.dirname(_settings_path()), suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(settings, handle, ensure_ascii=True, indent=2)
        os.replace(temporary, _settings_path())
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    reload_settings()


APP_PAD = 14

SETTINGS_ERROR = ""
try:
    reload_settings()
except (SettingsError, OSError) as exc:
    # Configuracao do usuario com problema: segue com os padroes da empresa e avisa.
    _SETTINGS = dict(_SETTINGS_DEFAULTS)
    try:
        _SETTINGS.update(load_company_standard("format_2d_settings.json"))
    except Exception:
        pass
    SETTINGS_ERROR = str(exc)
except ValueError as exc:
    SETTINGS_ERROR = str(exc)

try:
    PROFILE_2D = get_format_2d_config()
    PROFILE_3D = get_parameter_3d_config()
    PROFILE_2D_ERROR = ""
except (ProfileError, ValueError, OSError) as exc:
    PROFILE_2D = {}
    PROFILE_3D = {}
    PROFILE_2D_ERROR = str(exc)


def _cfg_write_view_order():
    views = PROFILE_2D.get("write_view_order") or ["Background View", "Main View"]
    return [str(v).strip() for v in views if str(v).strip()]


def _cfg_scale_view_name():
    return str(PROFILE_2D.get("scale_view_name") or "Front View")


# Legendas de corte (oxicorte, laser, agua). Ficam no codigo para funcionar
# mesmo com o perfil assinado antigo; se o perfil trouxer o mesmo componente,
# vale o do perfil.
CUT_LEGEND_COMPONENTS = ("comp-oxicut", "comp-laser-cut", "comp-water-cut")
_BUILTIN_OXYCUT_MAPPINGS = [
    {
        "component": name,
        "sheet_type": "oxycut",
        "skip_if_not_found": True,
        "field_mappings": [
            {"property": "txt-name-cut-d", "source": {"type": "name_cut_d"}},
            {"property": "txt-name-cut-s", "source": {"type": "name_cut_s"}},
        ],
    }
    for name in CUT_LEGEND_COMPONENTS
]


def _cfg_component_mappings():
    mappings = list(PROFILE_2D.get("component_mappings") or [])
    present = {str(item.get("component", "")).strip().lower() for item in mappings}
    for builtin in _BUILTIN_OXYCUT_MAPPINGS:
        if builtin["component"] not in present:
            mappings.append(copy.deepcopy(builtin))
    return mappings


def _component_applies_to_sheet(comp_cfg, sheet_type: str) -> bool:
    """Diz se um mapeamento de componente vale para o tipo de folha.

    Folha de oxicorte so recebe comp-label-ass e as legendas de corte.
    """
    component = str(comp_cfg.get("component", "")).strip()
    target = str(comp_cfg.get("sheet_type", "any")).strip().lower()
    if target == "group":
        return sheet_type == "CONJUNTO"
    if target == "part":
        return sheet_type == "PECA"
    if target in ("oxycut", "oxicorte"):
        return sheet_type == "OXICORTE"
    if sheet_type == "OXICORTE":
        return component == "comp-label-ass"
    return True


def _cfg_material_restrictions():
    return list(PROFILE_3D.get("material_restrictions") or [])


def _cfg_material_defaults():
    return list(PROFILE_3D.get("material_defaults") or [])


def _norm_upper(value) -> str:
    return str(value or "").strip().upper()


def _cfg_ignored_sheets():
    sheet_cfg = PROFILE_2D.get("sheet_processing") or {}
    values = sheet_cfg.get("ignored_sheet_names") or []
    return {str(item).strip().upper() for item in values if str(item).strip()}


def _cfg_paper_size_map():
    """Retorna map CatPaperSize(int) -> formato (A0/A1/A2/A3)."""
    result = dict(_CATIA_PAPER_SIZE_TO_FORMAT)
    sheet_cfg = PROFILE_2D.get("sheet_processing") or {}
    custom_map = sheet_cfg.get("paper_size_map") or {}
    if not isinstance(custom_map, dict):
        return result

    for key, value in custom_map.items():
        try:
            code = int(key)
            fmt = str(value).strip().upper()
            if fmt in ("A0", "A1", "A2", "A3"):
                result[code] = fmt
        except Exception:
            continue
    return result


def _cfg_sheet_type_markers():
    """Retorna marcadores de componente por tipo de folha.

    Formato esperado no perfil:
      sheet_type_markers: {
        "group": ["BOLT-TORQUE"],
        "part": ["comp-label-part"],
        "oxycut": ["comp-cut"]
      }
    """
    defaults = {
        "CONJUNTO": ["BOLT-TORQUE"],
        "PECA": ["comp-label-part"],
        "OXICORTE": ["comp-cut"],
    }

    sheet_cfg = PROFILE_2D.get("sheet_processing") or {}
    cfg = sheet_cfg.get("sheet_type_markers") or {}
    if not isinstance(cfg, dict):
        return defaults

    result = {
        "CONJUNTO": list(defaults["CONJUNTO"]),
        "PECA": list(defaults["PECA"]),
        "OXICORTE": list(defaults["OXICORTE"]),
    }
    key_map = {
        "group": "CONJUNTO",
        "part": "PECA",
        "oxycut": "OXICORTE",
        "oxicorte": "OXICORTE",
    }

    for raw_key, value in cfg.items():
        norm = key_map.get(str(raw_key).strip().lower())
        if not norm or not isinstance(value, list):
            continue
        cleaned = []
        for item in value:
            marker = str(item).strip()
            if marker:
                cleaned.append(marker)
        if cleaned:
            result[norm] = cleaned

    # As legendas de corte novas sempre identificam folha de oxicorte,
    # mesmo que o perfil assinado ainda liste so comp-cut.
    for marker in CUT_LEGEND_COMPONENTS:
        if marker.lower() not in {item.lower() for item in result["OXICORTE"]}:
            result["OXICORTE"].append(marker)

    return result


def _iter(coll):
    try:
        count = int(coll.Count)
    except Exception:
        return
    for idx in range(1, count + 1):
        try:
            yield coll.Item(idx)
        except Exception:
            continue


def _param_targets(obj):
    yield obj
    try:
        yield obj.ReferenceProduct
    except Exception:
        pass


def catia_get(obj, param_name: str):
    found_empty = False
    for target in _param_targets(obj):
        for coll_name in ("Parameters", "UserRefProperties"):
            try:
                coll = getattr(target, coll_name)
                val = coll.Item(param_name).Value
                if val is not None:
                    text = str(val).strip()
                    if text:
                        return text
                found_empty = True
            except Exception:
                pass
    return "" if found_empty else None


def set_field(doc, sheet_idx: int, view_name: str, component: str, text_name: str, value: str) -> bool:
    try:
        comps = doc.Sheets.Item(sheet_idx).Views.Item(view_name).Components
    except Exception:
        return False

    comp_low = component.lower()
    written = False
    for comp in _iter(comps):
        try:
            if comp_low not in comp.Name.lower():
                continue
            comp.GetModifiableObject(text_name).Text = value
            written = True
        except Exception:
            continue
    return written


def set_field_any_view(doc, sheet_idx: int, component: str, text_name: str, value: str, preferred_views=None) -> bool:
    """Escreve o campo em TODAS as vistas onde o componente existir."""
    written = False
    seen = set()

    for view_name in preferred_views or ("Background View", "Main View"):
        seen.add(str(view_name).strip().lower())
        if set_field(doc, sheet_idx, view_name, component, text_name, value):
            written = True

    try:
        views = doc.Sheets.Item(sheet_idx).Views
        for view in _iter(views):
            try:
                vname = str(view.Name).strip()
                if vname.lower() not in seen:
                    seen.add(vname.lower())
                    if set_field(doc, sheet_idx, vname, component, text_name, value):
                        written = True
            except Exception:
                continue
    except Exception:
        pass

    return written


def _set_justification(doc, sheet_idx: int, view_name: str, component: str, text_name: str, justification: int) -> bool:
    try:
        comps = doc.Sheets.Item(sheet_idx).Views.Item(view_name).Components
    except Exception:
        return False
    comp_low = component.lower()
    written = False
    for comp in _iter(comps):
        try:
            if comp_low not in comp.Name.lower():
                continue
            comp.GetModifiableObject(text_name).Justification = justification
            written = True
        except Exception:
            continue
    return written


def set_justification_any_view(doc, sheet_idx: int, component: str, text_name: str, justification: int, preferred_views=None) -> bool:
    for view_name in preferred_views or ("Background View", "Main View"):
        if _set_justification(doc, sheet_idx, view_name, component, text_name, justification):
            return True
    try:
        views = doc.Sheets.Item(sheet_idx).Views
        for view in _iter(views):
            try:
                if _set_justification(doc, sheet_idx, view.Name, component, text_name, justification):
                    return True
            except Exception:
                continue
    except Exception:
        pass
    return False


def get_field(doc, sheet_idx: int, view_name: str, component: str, text_name: str):
    """Le o texto de um campo no desenho. Retorna str ou None se nao encontrado."""
    try:
        comps = doc.Sheets.Item(sheet_idx).Views.Item(view_name).Components
    except Exception:
        return None
    comp_low = component.lower()
    for comp in _iter(comps):
        try:
            if comp_low not in comp.Name.lower():
                continue
            return str(comp.GetModifiableObject(text_name).Text).strip()
        except Exception:
            continue
    return None


def get_field_any_view(doc, sheet_idx: int, component: str, text_name: str, preferred_views=None):
    """Le o texto do primeiro campo encontrado em qualquer vista. Retorna str ou None."""
    for view_name in preferred_views or ("Background View", "Main View"):
        val = get_field(doc, sheet_idx, view_name, component, text_name)
        if val is not None:
            return val
    try:
        views = doc.Sheets.Item(sheet_idx).Views
        for view in _iter(views):
            try:
                val = get_field(doc, sheet_idx, view.Name, component, text_name)
                if val is not None:
                    return val
            except Exception:
                continue
    except Exception:
        pass
    return None


def get_justification_any_view(doc, sheet_idx: int, component: str, text_name: str, preferred_views=None):
    """Le a justificativa de um campo de texto. Retorna int ou None."""
    for view_name in preferred_views or ("Background View", "Main View"):
        try:
            comps = doc.Sheets.Item(sheet_idx).Views.Item(view_name).Components
            comp_low = component.lower()
            for comp in _iter(comps):
                try:
                    if comp_low not in comp.Name.lower():
                        continue
                    return int(comp.GetModifiableObject(text_name).Justification)
                except Exception:
                    continue
        except Exception:
            continue
    return None


def _basename_no_ext(text: str) -> str:
    return os.path.splitext(os.path.basename(str(text)))[0].strip().lower()


def _find_open_3d(catia_app, hint: str):
    target = _basename_no_ext(hint)
    try:
        docs = []
        for doc in _iter(catia_app.Documents):
            name_low = str(doc.Name).lower()
            if name_low.endswith(".catproduct") or name_low.endswith(".catpart"):
                docs.append(doc)

        for doc in docs:
            if _basename_no_ext(doc.Name) == target:
                return doc

        # Casamento parcial so e aceito quando ha UM unico candidato.
        # Com dois ou mais (ex.: conjunto e peca, ou versao _old), nao adivinha.
        partial = []
        for doc in docs:
            base = _basename_no_ext(doc.Name)
            if target and (target in base or base in target):
                partial.append(doc)
        if len(partial) == 1:
            return partial[0]
    except Exception:
        pass
    return None


def _find_open_group(catia_app):
    """Conjunto (.CATProduct com nome XBP de item ASS) aberto no CATIA, quando ha so um.

    Usado quando o desenho nao tem folha de conjunto (ex.: desenho so de oxicorte).
    Com dois ou mais candidatos, nao adivinha.
    """
    candidates = []
    try:
        for d in _iter(catia_app.Documents):
            name = str(d.Name)
            if not name.lower().endswith(".catproduct"):
                continue
            parsed = parse_xbp_name(name)
            if parsed is not None and parsed["item"] == "ASS":
                candidates.append(d)
    except Exception:
        return None
    return candidates[0] if len(candidates) == 1 else None


def get_3d_root_for_sheet(catia_app, doc, sheet_idx: int):
    """
    Retorna (root_obj, doc3d, error) de uma folha sem ativar/renderizar visualmente.
    - Lê GenerativeBehavior diretamente sem Activate() para evitar travamento
    - Busca apenas em documentos já abertos
    - Não abre automaticamente 3D para manter performance em desenhos grandes
    """
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        n_views = int(sheet.Views.Count)
    except Exception as exc:
        return None, None, f"Folha {sheet_idx} inacessivel: {exc}"

    hints = []
    gen_found = 0

    # Primeira (e unica) passada: tenta ler GenerativeBehavior SEM ativar a folha
    # Isso evita renderizacao visual que causa travamento em desenhos grandes
    for i in range(1, n_views + 1):
        try:
            view = sheet.Views.Item(i)
            gen = view.GenerativeBehavior
            gen_found += 1
        except Exception:
            continue

        try:
            doc3d = gen.Document
            name_low = str(doc3d.Name).lower()
            if name_low.endswith(".catproduct"):
                return doc3d.Product, doc3d, None
            if name_low.endswith(".catpart"):
                return doc3d.Part, doc3d, None
            hints.append(doc3d.Name)
        except Exception:
            try:
                hints.append(str(gen.Document.Name))
            except Exception:
                pass

    # Se encontrou dica de nome, tenta localizar em docs abertos (sem abrir novos)
    for hint in hints:
        guessed = _find_open_3d(catia_app, hint)
        if guessed is None:
            continue
        try:
            name_low = str(guessed.Name).lower()
            if name_low.endswith(".catproduct"):
                return guessed.Product, guessed, None
            if name_low.endswith(".catpart"):
                return guessed.Part, guessed, None
        except Exception:
            continue

    if gen_found == 0:
        return None, None, "Nenhuma vista generativa encontrada na folha."
    return None, None, "Referencia 3D nao esta aberta. Abra o arquivo 3D no CATIA antes de executar."


def _scale_to_str(scale_value: float) -> str:
    if scale_value > 1:
        if abs(scale_value - round(scale_value)) < 1e-6:
            return f"{int(round(scale_value))}:1"
        ratio = f"{scale_value:.2f}".rstrip("0").rstrip(".")
        return f"{ratio}:1"
    if scale_value == 1:
        return "1:1"
    if scale_value == 0.5:
        return "1:2"
    if 0.32 < scale_value < 0.34:
        return "1:3"
    if scale_value == 0.25:
        return "1:4"
    if scale_value == 0.2:
        return "1:5"
    if scale_value == 0.1:
        return "1:10"
    if scale_value <= 0:
        return "VERIFICAR"

    inv = 1.0 / scale_value
    if abs(inv - round(inv)) < 1e-6:
        return f"1:{int(round(inv))}"
    return f"1:{inv:.2f}"


def get_front_view_scale(sheet, view_name: str):
    """
    Tenta ler a escala da vista configurada (view_name).
    Se nao encontrada, usa a primeira vista 3D disponivel na folha.
    Levanta RuntimeError apenas se nao houver nenhuma vista 3D.
    """
    _skip = {"background view", "main view"}
    preferred = None
    candidates = []

    for view in _iter(sheet.Views):
        try:
            name = str(view.Name).strip()
        except Exception:
            continue
        name_low = name.lower()
        if name_low == str(view_name).strip().lower():
            preferred = view
        elif name_low not in _skip:
            try:
                float(view.Scale2)  # verifica se a escala e legivel
                candidates.append(view)
            except Exception:
                pass

    target = preferred or (candidates[0] if candidates else None)

    if target is None:
        raise RuntimeError(
            "Nenhuma vista 3D encontrada na folha. "
            "Verifique se ha vistas geradas a partir do 3D."
        )

    try:
        return _scale_to_str(float(target.Scale2))
    except Exception:
        # vista preferida falhou — tenta as candidatas
        for alt in candidates:
            try:
                return _scale_to_str(float(alt.Scale2))
            except Exception:
                continue
        raise RuntimeError(
            f"Falha ao ler escala de '{str(target.Name)}'. "
            "Verifique as vistas na folha."
        )


def get_main_view_scale(sheet):
    """Escala da Main View: usada na folha de oxicorte sem vista 3D,
    quando o desenho (ex.: chapa desdobrada copiada do ZW) foi colado direto nela."""
    for view in _iter(sheet.Views):
        try:
            if str(view.Name).strip().lower() == "main view":
                return _scale_to_str(float(view.Scale2))
        except Exception:
            continue
    raise RuntimeError("Main View sem escala legivel.")


def _parse_doc_name(raw_name: str):
    return parse_xbp_name(raw_name)


def _group_side_mode(parsed: dict) -> str:
    """Retorna modo de lado do grupo: D/S, D, S, Z ou vazio."""
    if not isinstance(parsed, dict):
        return ""
    has_d = bool(parsed.get("has_d"))
    has_s = bool(parsed.get("has_s"))
    has_z = bool(parsed.get("has_z"))
    if has_d and has_s:
        return "D/S"
    if has_d:
        return "D"
    if has_s:
        return "S"
    if has_z:
        return "Z"
    return ""


_SHEET_TYPES = ("CONJUNTO", "PECA", "OXICORTE")


def _find_instance_in_sheet(doc, sheet_idx: int, name_contains: str, exact: bool = False):
    """Retorna o primeiro componente da folha (em qualquer vista) cujo nome contenha name_contains."""
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        needle = str(name_contains).strip().lower()
        if not needle:
            return None

        for view in _iter(sheet.Views):
            try:
                comps = view.Components
            except Exception:
                continue
            for comp in _iter(comps):
                try:
                    if (_managed_name(comp.Name, [needle]) if exact else needle in comp.Name.lower()):
                        return comp
                except Exception:
                    continue
    except Exception:
        pass
    return None


def _detect_sheet_type(doc, sheet_idx: int, doc3d_name: str = "", drawing_base: str = "") -> str:
    """Classifica a folha por assinatura de componentes (sem depender da vista).

    Regras:
    - comp-cut     => OXICORTE
    - comp-label-part => PECA
    - BOLT-TORQUE   => CONJUNTO

    comp-cut tem prioridade sobre legendas genericas. Sem marcador reconhecido,
    a folha permanece NAO_IDENTIFICADO, nunca OXICORTE por ausencia de legenda.
    """
    markers = _cfg_sheet_type_markers()

    for marker in markers.get("OXICORTE", []):
        if _find_instance_in_sheet(doc, sheet_idx, marker, exact=True) is not None:
            return "OXICORTE"
    for marker in markers.get("PECA", []):
        if _find_instance_in_sheet(doc, sheet_idx, marker) is not None:
            return "PECA"
    for marker in markers.get("CONJUNTO", []):
        if _find_instance_in_sheet(doc, sheet_idx, marker) is not None:
            return "CONJUNTO"
    return "NAO_IDENTIFICADO"


def _sheet_type_expected_markers(sheet_type: str) -> list:
    markers = _cfg_sheet_type_markers()
    return list(markers.get(str(sheet_type).strip().upper(), []))


def _read_group_label_cache(doc, sheet_idx: int, write_views) -> dict:
    """Le os valores ja escritos de comp-label-ass na folha de grupo.
    Retorna dict {prop_name: value} excluindo os campos por folha (txt-sheet, txt-total-sheet).
    Esse cache e usado nas folhas de peca para replicar os dados do conjunto.
    """
    _PER_SHEET = {"txt-sheet", "txt-total-sheet", "txt-scale"}
    cache = {}
    for comp_cfg in _cfg_component_mappings():
        if str(comp_cfg.get("component", "")).strip() != "comp-label-ass":
            continue
        for mapping in (comp_cfg.get("field_mappings") or []):
            prop_name = str(mapping.get("property", "")).strip()
            if prop_name in _PER_SHEET:
                continue
            val = get_field_any_view(doc, sheet_idx, "comp-label-ass", prop_name,
                                     preferred_views=list(write_views))
            if val is not None:
                cache[prop_name] = val
        break  # comp-label-ass encontrado, nao precisa continuar
    return cache


def _get_detail_sheet(doc):
    """Retorna a sheet DETAIL (ultima folha) ou None se nao encontrada."""
    try:
        total = int(doc.Sheets.Count)
        if total > 0:
            return doc.Sheets.Item(total)
    except Exception:
        pass
    return None


def _get_background_view(sheet):
    """Retorna a Background View da sheet ou None."""
    try:
        return sheet.Views.Item("Background View")
    except Exception:
        pass
    return None


def _get_component_view(doc, component_name: str):
    """Retorna o DrawingView da sheet DETAIL cujo nome corresponde ao componente.
    Este view e o template passado para Components.Add(view, x, y).
    Busca primeiro na ultima sheet (DETAIL), depois nas demais."""
    component_low = component_name.lower()
    try:
        total = int(doc.Sheets.Count)
        sheet_order = list(range(total, 0, -1))
        for sheet_idx in sheet_order:
            try:
                sheet = doc.Sheets.Item(sheet_idx)
                for view in _iter(sheet.Views):
                    try:
                        if component_low in str(view.Name).lower():
                            return view
                    except Exception:
                        continue
            except Exception:
                continue
    except Exception:
        pass
    return None


def _delete_component_via_selection(doc, comp) -> bool:
    """Remove componente via Selection.Delete() (API nativa CATIA V5)."""
    try:
        selection = doc.Selection
    except Exception:
        return False

    try:
        selection.Clear()
    except Exception:
        pass

    try:
        selection.Add(comp)
    except Exception:
        return False

    try:
        selection.Delete()
        return True
    except Exception:
        try:
            selection.Clear()
        except Exception:
            pass
        return False


def _delete_components_by_predicate(doc, sheet_idx: int, match_fn, max_passes: int = 3) -> bool:
    """Remove componentes de todas as views da folha usando Selection+Delete."""
    # Ativa documento e folha para garantir contexto correto
    try:
        doc.Activate()
    except Exception:
        pass
    
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        sheet.Activate()
    except Exception:
        pass
    
    deleted_any = False
    try:
        sheet = doc.Sheets.Item(sheet_idx)
    except Exception:
        return False

    for _ in range(max(1, int(max_passes))):
        pass_deleted = False
        for view in _iter(sheet.Views):
            try:
                comps = view.Components
            except Exception:
                continue

            to_delete = []
            for comp in _iter(comps):
                try:
                    name = str(comp.Name)
                    if match_fn(name):
                        to_delete.append(comp)
                except Exception:
                    continue

            for comp in to_delete:
                if _delete_component_via_selection(doc, comp):
                    deleted_any = True
                    pass_deleted = True

        if not pass_deleted:
            break

    return deleted_any


def _delete_plate_instances(doc, sheet_idx: int, component_name: str) -> bool:
    """Deleta todas as instancias de um componente em qualquer view da folha."""
    component_low = str(component_name or "").lower()
    
    # Ativa documento para garantir contexto correto ao manipular componentes
    try:
        doc.Activate()
    except Exception:
        pass
    
    return _delete_components_by_predicate(
        doc,
        sheet_idx,
        lambda name: _managed_name(name, [component_name]),
        max_passes=3,
    )


def _insert_plate_component(doc, sheet_idx: int, component_name: str, x: float, y: float):
    """Insere nova instancia de componente no Background View nas coordenadas (x, y).
    Usa Components.Add(view, x, y) onde view e o DrawingView template da sheet DETAIL,
    conforme a API CATIA: bgView.Components.Add(compView, x, y)."""
    
    # Ativa documento para garantir contexto correto ao manipular componentes
    try:
        doc.Activate()
    except Exception:
        pass
    
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        view = _get_background_view(sheet)
        if view is None:
            raise RuntimeError(f"Background View nao encontrada na folha {sheet_idx}.")

        # Busca o DrawingView template na sheet DETAIL
        comp_view = _get_component_view(doc, component_name)
        if comp_view is None:
            raise RuntimeError(f"View template '{component_name}' nao encontrada na sheet DETAIL.")

        # Instancia o componente passando o view template e as coordenadas
        instance = view.Components.Add(comp_view, float(x), float(y))
        if instance is None:
            raise RuntimeError(f"Components.Add retornou None para '{component_name}'.")

        return instance

    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Erro ao inserir '{component_name}': {exc}")


# Coordenadas X da rugosidade por formato de folha (Y fixo = 210)

# Mapeamento da enum CatPaperSize do CATIA.
# Valores conhecidos:
#   catPaperA0 = 2
#   catPaperA1 = 3
#   catPaperA2 = 4
#   catPaperA3 = 5
_CATIA_PAPER_SIZE_TO_FORMAT = {
    2: "A0",
    3: "A1",
    4: "A2",
    5: "A3",
}


def _get_sheet_format(sheet) -> str:
    """Determina o formato da folha (A0/A1/A2/A3).

    Prioriza o enum PaperSize do CATIA (catPaperA0=2, catPaperA1=3,
    catPaperA2=4, catPaperA3=5). Se indisponivel, usa fallback por dimensoes.
    CATIA pode retornar PaperWidth/PaperHeight em metros ou milimetros.
    Se os valores forem < 10, assume metros e converte para mm (*1000).
    """
    try:
        paper_size = int(sheet.PaperSize)
        fmt = _cfg_paper_size_map().get(paper_size)
        if fmt:
            return fmt
    except Exception:
        pass

    try:
        w = float(sheet.PaperWidth)
        h = float(sheet.PaperHeight)
        # Normaliza para milimetros
        if max(w, h) < 10:
            w *= 1000
            h *= 1000
        # Usa a maior dimensao (cobre paisagem e retrato)
        width = max(w, h)
        for expected, name in ((1189, "A0"), (841, "A1"), (594, "A2"), (420, "A3")):
            if abs(width - expected) <= 3:
                return name
    except Exception:
        pass
    return ""


def _get_roughness_xy(sheet) -> tuple:
    """Retorna as coordenadas (x, y) onde a rugosidade deve ser inserida conforme o formato da folha."""
    return _component_xy("roughness", sheet)


def _get_fix_mov_xy(sheet) -> tuple:
    """Retorna as coordenadas (x, y) onde comp-fix/comp-mov deve ser inserido conforme o formato da folha."""
    return _component_xy("fix_mov", sheet)


def _component_xy(family, sheet):
    fmt = _get_sheet_format(sheet)
    coordinates = PROFILE_2D.get("component_coordinates", {}).get(family, {}).get(fmt)
    if not coordinates or len(coordinates) != 2:
        raise RuntimeError(f"Coordenada {family} nao definida para formato {fmt or 'desconhecido'}.")
    return tuple(coordinates)


def _managed_name(name, family):
    lowered = str(name).lower()
    return any(lowered == component.lower() or lowered.startswith(component.lower() + ".") for component in family)


def _visual_components(doc, sheet_idx, family):
    sheet = doc.Sheets.Item(sheet_idx)
    return [component for view in _iter(sheet.Views) for component in _iter(view.Components)
            if _managed_name(component.Name, family)]


def _visual_mismatches(doc, sheet_idx, family, expected, coordinates=None):
    instances = _visual_components(doc, sheet_idx, family)
    actual = ", ".join(str(component.Name) for component in instances)
    if expected is None:
        return [("[CHECK] Simbolo", "sem componente", actual)] if instances else []
    if len(instances) != 1 or not _managed_name(instances[0].Name, [expected]):
        return [("[CHECK] Simbolo", f"uma instancia de {expected}", actual or "[ausente]")]
    if coordinates is not None:
        position = (float(instances[0].x), float(instances[0].y))
        if any(abs(position[index] - coordinates[index]) > 0.01 for index in (0, 1)):
            return [(f"[CHECK] Posicao {expected}", str(coordinates), str(position))]
    return []


def _sync_visual_component(doc, sheet_idx, family, expected, coordinates=None):
    sheet = doc.Sheets.Item(sheet_idx)
    instances = _visual_components(doc, sheet_idx, family)
    if not expected:
        _delete_components_by_predicate(doc, sheet_idx, lambda name: _managed_name(name, family))
        remaining = _visual_components(doc, sheet_idx, family)
        if remaining:
            raise RuntimeError("Nao foi possivel remover todos os componentes gerenciados.")
        return "removida" if instances else "sem_parametro"
    if not coordinates:
        raise RuntimeError("Posicao de componente nao definida.")
    if len(instances) == 1 and _managed_name(instances[0].Name, [expected]):
        instances[0].x, instances[0].y = map(float, coordinates)
        return "ja_correta"
    if _get_component_view(doc, expected) is None or _get_background_view(sheet) is None:
        raise RuntimeError(f"Template ou Background View ausente para {expected}; componentes preservados.")
    _delete_components_by_predicate(doc, sheet_idx, lambda name: _managed_name(name, family))
    remaining = _visual_components(doc, sheet_idx, family)
    if remaining:
        raise RuntimeError("Exclusao incompleta; nova instancia nao foi inserida.")
    _insert_plate_component(doc, sheet_idx, expected, *coordinates)
    return "substituida" if instances else "inserida"


def _get_roughness_component_for_value(roughness_value: str):
    """Retorna o nome do componente comp-roughness-N a partir do valor 'final' gravado no 3D.
    O valor no 3D e o campo 'final' (ex: '0 (6.3)'). Faz lookup por esse valor.
    Tambem aceita o nome do componente diretamente para compatibilidade com versoes legadas."""
    try:
        from standard_loader import load_company_standard
        standard = load_company_standard("parameters_3d.json")
        roughness_components = standard.get("roughness_components") or []

        val = str(roughness_value).strip()
        for component_cfg in roughness_components:
            comp_name = component_cfg.get("name", "").strip()
            # Lookup por 'final' (valor novo)
            if val == str(component_cfg.get("final", "")).strip():
                return comp_name
            # Lookup por nome do componente (compatibilidade legada)
            if val == comp_name:
                return comp_name

    except Exception:
        pass

    return None


def _delete_fix_mov_instances(doc, sheet_idx: int) -> bool:
    """Deleta todas as instancias de comp-fix/comp-mov em qualquer vista da folha."""
    return _delete_components_by_predicate(
        doc,
        sheet_idx,
        lambda name: ("comp-fix" in str(name).lower()) or ("comp-mov" in str(name).lower()),
        max_passes=3,
    )


def _delete_roughness_instances(doc, sheet_idx: int) -> bool:
    """Deleta todas as instancias comp-roughness-* em qualquer vista da folha."""
    return _delete_components_by_predicate(
        doc,
        sheet_idx,
        lambda name: str(name).lower().startswith("comp-roughness-"),
        max_passes=3,
    )


def _find_instance_in_bg(doc, sheet_idx: int, name_contains: str):
    """Retorna o primeiro componente no Background View cujo nome contenha name_contains, ou None."""
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        view = _get_background_view(sheet)
        if view is None:
            return None
        needle = name_contains.lower()
        for comp in _iter(view.Components):
            try:
                if needle in comp.Name.lower():
                    return comp
            except Exception:
                continue
    except Exception:
        pass
    return None


def _find_fix_mov_instance(doc, sheet_idx: int):
    """Retorna (nome, instancia) do primeiro comp-fix ou comp-mov no Background View, ou (None, None)."""
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        view = _get_background_view(sheet)
        if view is None:
            return None, None
        for comp in _iter(view.Components):
            try:
                name_low = comp.Name.lower()
                if "comp-fix" in name_low or "comp-mov" in name_low:
                    return comp.Name, comp
            except Exception:
                continue
    except Exception:
        pass
    return None, None


def _list_fix_mov_instances(doc, sheet_idx: int):
    """Retorna lista de nomes de instancias comp-fix/comp-mov em qualquer vista da folha."""
    names = []
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        for view in _iter(sheet.Views):
            try:
                comps = view.Components
            except Exception:
                continue
            for comp in _iter(comps):
                try:
                    name = str(comp.Name)
                    name_low = name.lower()
                    if "comp-fix" in name_low or "comp-mov" in name_low:
                        names.append(name)
                except Exception:
                    continue
    except Exception:
        pass
    return names


def _find_roughness_instance(doc, sheet_idx: int):
    """Retorna (nome, instancia) do primeiro comp-roughness-* no Background View, ou (None, None)."""
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        view = _get_background_view(sheet)
        if view is None:
            return None, None
        for comp in _iter(view.Components):
            try:
                if comp.Name.lower().startswith("comp-roughness-"):
                    return comp.Name, comp
            except Exception:
                continue
    except Exception:
        pass
    return None, None


def _list_roughness_instances(doc, sheet_idx: int):
    """Retorna lista de nomes de instancias comp-roughness-* em qualquer vista da folha."""
    names = []
    try:
        sheet = doc.Sheets.Item(sheet_idx)
        for view in _iter(sheet.Views):
            try:
                comps = view.Components
            except Exception:
                continue
            for comp in _iter(comps):
                try:
                    name = str(comp.Name)
                    if name.lower().startswith("comp-roughness-"):
                        names.append(name)
                except Exception:
                    continue
    except Exception:
        pass
    return names


def _sheets_with_name_problem(sheets, group_context=None) -> dict:
    """{lin: (nome_3d, motivo)} das folhas que NAO serao preenchidas por nome 3D fora do padrao.

    Usa o 3D ligado a folha; a folha de oxicorte usa sempre o conjunto.
    Folhas sem 3D nenhum ficam de fora: o processamento normal ja avisa.
    Nada e fechado nem alterado no CATIA: a folha so fica sem preencher.
    """
    group_name = str((group_context or {}).get("doc_name", "") or "")
    problems = {}
    for sheet_info in sheets:
        sheet_type = str(sheet_info.get("type", "")).strip().upper()
        if sheet_type not in _SHEET_TYPES:
            continue
        name = str(sheet_info.get("doc3d_name", "") or "")
        if sheet_type == "OXICORTE":
            # Oxicorte so le o nome do CONJUNTO (legendas de corte e de conjunto).
            # O nome da peca da vista, se houver, nao importa.
            if group_name or not name.lower().endswith(".catproduct"):
                name = group_name
        if not name:
            continue
        reason = sheet_name_problem(sheet_type, name)
        if reason:
            problems[int(sheet_info["lin"])] = (os.path.splitext(os.path.basename(name))[0], reason)
    return problems


def _pull_confirmation_text(rename_plan, settings=None, max_lines: int = 8, skipped=None, sheets=None) -> str:
    """Texto da confirmacao antes de gravar: datas configuradas, folhas que mudam de nome
    e folhas que nao serao preenchidas por nome 3D fora do padrao."""
    settings = settings if settings is not None else _SETTINGS
    date = str(settings.get("date", "")).strip() or "(vazia)"
    date_rev = str(settings.get("date_rev", "")).strip() or "(vazia)"
    lines = [
        f"Data do desenho: {date}",
        f"Data de revisao: {date_rev}",
        "(para mudar, use Configuracoes)",
        "",
    ]
    if rename_plan:
        lines.append(f"{len(rename_plan)} folha(s) serao renomeadas:")
        for _lin, current, target in rename_plan[:max_lines]:
            lines.append(f"  {current} -> {target}")
        if len(rename_plan) > max_lines:
            lines.append(f"  ... e mais {len(rename_plan) - max_lines}")
    else:
        lines.append("Nenhuma folha precisa ser renomeada.")
    if skipped:
        names = {int(s["lin"]): str(s.get("name", "")) for s in (sheets or [])}
        lines += ["", f"{len(skipped)} folha(s) NAO serao preenchidas (nome 3D fora do padrao):"]
        items = sorted(skipped.items())
        for lin, (doc_name, reason) in items[:max_lines]:
            label = names.get(lin) or f"Folha {lin}"
            lines.append(f"  {label}: {doc_name} ({reason})")
        if len(items) > max_lines:
            lines.append(f"  ... e mais {len(items) - max_lines}")
        lines.append("Corrija o nome no CATIA e rode de novo. Nenhum arquivo sera fechado.")
    lines += ["", "Os campos do desenho serao gravados. Salve o desenho antes, se quiser poder voltar.", "", "Continuar?"]
    return "\n".join(lines)


def _collapse_repeated_warnings(warns, min_repeat: int = 3) -> list:
    """Junta avisos 'campo: mensagem' com a mesma mensagem em uma linha so.

    Ex.: 13 campos com 'Nome XBP invalido...' viram
    'Nome XBP invalido... (13 campos: comp-label-ass.txt-ass, ...)'.
    """
    groups = {}
    order = []
    for warn in warns:
        text = str(warn)
        field, sep, message = text.partition(": ")
        key = message if sep and field and " " not in field.strip() else None
        if key is None:
            order.append(("raw", text))
            continue
        if key not in groups:
            groups[key] = []
            order.append(("group", key))
        groups[key].append(field)
    result = []
    for kind, value in order:
        if kind == "raw":
            result.append(value)
            continue
        fields = groups[value]
        if len(fields) >= min_repeat:
            shown = ", ".join(fields[:3]) + (", ..." if len(fields) > 3 else "")
            result.append(f"{value} ({len(fields)} campos: {shown})")
        else:
            result.extend(f"{field}: {value}" for field in fields)
    return result


def _plan_fiat_renames(doc, sheets, log=None) -> list:
    """Lista (lin, nome_atual, nome_novo) das folhas que mudam de nome no padrao FIAT."""
    plan = []
    seq = 0
    for sheet_info in sheets:
        sheet_type = str(sheet_info.get("type", "")).strip().upper()
        if sheet_type not in _SHEET_TYPES:
            if log is not None:
                log("WARN", f"Folha {sheet_info.get('name', '')!r} sem tipo reconhecido; nome preservado.")
            continue
        seq += 1
        suffix = "COMPL" if sheet_type == "CONJUNTO" else "PARTI"
        target_name = f"{seq:02d}_{suffix}"
        try:
            current_name = str(doc.Sheets.Item(int(sheet_info["lin"])).Name).strip()
        except Exception:
            continue
        if current_name.upper() == "DETAIL":
            continue
        if current_name != target_name:
            plan.append((int(sheet_info["lin"]), current_name, target_name))
    return plan


class Engetak2DFormatsApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title(f"EngetakXBP {APP_VERSION} - Formatos 2D")
        self.configure(bg=BG)
        self.geometry("1120x720")
        self.minsize(860, 580)

        self._license_payload = None
        self._license_days = 0
        self._catia = None
        self._doc = None
        self._sheets = []

        self._count_ok = 0
        self._count_warn = 0
        self._count_err = 0
        self._sheet_log_buffer = None
        self._wants_back = False
        self._is_busy = False
        self._action_buttons = []
        self._temp_cg_debug_seen = set()
        self._temp_debug_log_path = os.path.join(tempfile.gettempdir(), "engetakxbp_cg_debug.log")
        # Cache de parametros 3D: {doc_basename_lower: {param_name: value}}
        # Populado em _classify_all_sheets() e descartado ao final de cada execucao.
        self._3d_params_cache: dict = {}

        self._apply_styles()
        self._build_shell()
        self._connect()
        self.bind("<F5>",             lambda _e: self._connect())
        self.bind("<Control-r>",      lambda _e: self._connect())
        self.bind("<Control-Return>", lambda _e: self._pull_from_3d())
        self.bind("<Control-q>",      lambda _e: self._qa_check())

    def _open_settings(self):
        dialog = tk.Toplevel(self)
        dialog.title("Configuracoes - EngetakXBP")
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        variables = {}
        fields = (("project", "Projeto"), ("line", "Linha"), ("model", "Modelo"),
                  ("date", "Data (DD.MM.AAAA)"), ("date_rev", "Revisao (DD.MM.AAAA)"),
                  ("plate_d", "Plaqueta D"), ("plate_s", "Plaqueta S"), ("plate_z", "Plaqueta Z"))
        for row, (key, label) in enumerate(fields):
            tk.Label(dialog, text=label, bg=BG, fg=FG).grid(row=row, column=0, sticky="w", padx=12, pady=6)
            variable = tk.StringVar(value=_get_setting(key))
            variables[key] = variable
            tk.Entry(dialog, textvariable=variable, width=48, bg=ALT, fg=FG,
                     insertbackground=FG).grid(row=row, column=1, padx=12, pady=6)

        def save():
            try:
                save_settings({key: variable.get() for key, variable in variables.items()})
            except (ValueError, OSError) as exc:
                messagebox.showerror("Configuracoes", str(exc), parent=dialog)
                return
            dialog.destroy()

        tk.Button(dialog, text="Salvar", command=save, bg=ACCENT, fg=BG).grid(
            row=len(fields), column=1, sticky="e", padx=12, pady=12)
        dialog.bind("<Escape>", lambda event: dialog.destroy())

    def _apply_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Accent.Horizontal.TProgressbar",
            troughcolor=ROW, bordercolor=ROW,
            background=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
        )

    def _set_actions_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        for btn in self._action_buttons:
            try:
                btn.configure(state=state)
            except Exception:
                pass

    def _begin_busy(self, text: str, determinate: bool = False, maximum: int = 100):
        self._is_busy = True
        self._set_actions_enabled(False)
        self.configure(cursor="watch")
        self._lbl_busy.configure(text=text)
        if determinate:
            self._progress.configure(mode="determinate", maximum=max(1, int(maximum)), value=0)
        else:
            self._progress.configure(mode="indeterminate")
            self._progress.start(9)
        self._progress.grid()
        self.update_idletasks()

    def _step_busy(self, value: int = None, text: str = None):
        if not self._is_busy:
            return
        if text is not None:
            self._lbl_busy.configure(text=str(text))
        if value is not None and str(self._progress.cget("mode")) == "determinate":
            self._progress.configure(value=value)
        self.update_idletasks()

    def _end_busy(self):
        if not self._is_busy:
            return
        try:
            if str(self._progress.cget("mode")) == "indeterminate":
                self._progress.stop()
        except Exception:
            pass
        self._progress.grid_remove()
        self._lbl_busy.configure(text="")
        self.configure(cursor="")
        self._is_busy = False
        self._set_actions_enabled(True)
        self.update_idletasks()

    def _go_back(self):
        self._wants_back = True
        self.destroy()

    def set_license(self, payload, days_left):
        self._license_payload = payload
        self._license_days = days_left
        text, color = licensing.format_status(payload, days_left)
        self._lbl_license.config(text=text, fg=color)

    def _build_shell(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0)   # header + status + actions
        self.grid_rowconfigure(1, weight=0, minsize=2)  # divider teal
        self.grid_rowconfigure(2, weight=1)   # content

        # ── Linha 0: bloco superior (titulo + status + acoes) ──
        top = tk.Frame(self, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=APP_PAD, pady=(APP_PAD, 6))
        top.grid_columnconfigure(0, weight=1)

        # Titulo + licenca
        title_row = tk.Frame(top, bg=BG)
        title_row.grid(row=0, column=0, sticky="ew")
        title_row.grid_columnconfigure(0, weight=1)

        tk.Label(
            title_row,
            text="ENGETAK NEXT - FORMATOS 2D",
            bg=BG, fg=ACCENT,
            font=("Segoe UI", 15, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self._lbl_license = tk.Label(
            title_row, text="Licenca: ...", bg=BG, fg=MUTED,
            font=("Segoe UI", 9), anchor="e",
        )
        self._lbl_license.grid(row=0, column=1, sticky="e")

        # Status + busy + progressbar
        status_row = tk.Frame(top, bg=BG)
        status_row.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        status_row.grid_columnconfigure(0, weight=1)

        self._lbl_status = tk.Label(
            status_row, text="Aguardando conexao com CATIA...",
            bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w",
        )
        self._lbl_status.grid(row=0, column=0, sticky="w")

        self._lbl_busy = tk.Label(
            status_row, text="", bg=BG, fg=ACCENT,
            font=("Segoe UI", 9, "bold"), anchor="e",
        )
        self._lbl_busy.grid(row=0, column=1, sticky="e", padx=(12, 0))

        self._progress = ttk.Progressbar(
            status_row,
            style="Accent.Horizontal.TProgressbar",
            orient="horizontal", mode="indeterminate", length=200,
        )
        self._progress.grid(row=0, column=2, sticky="e", padx=(10, 0))
        self._progress.grid_remove()

        # Botoes de acao
        actions = tk.Frame(top, bg=BG)
        actions.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        left_actions = tk.Frame(actions, bg=BG)
        left_actions.pack(side="left")
        right_actions = tk.Frame(actions, bg=BG)
        right_actions.pack(side="right")

        def _btn(parent, text, cmd, accent=False, fg_override=None, side="left", padx=(0, 8)):
            bg = ACCENT if accent else BTN_NEG
            fg = (BG if accent else FG) if fg_override is None else fg_override
            b = tk.Button(
                parent, text=text, command=cmd, bg=bg, fg=fg,
                relief="flat", font=("Segoe UI", 9, "bold"),
                padx=12, pady=6, cursor="hand2", bd=0, takefocus=0,
                activebackground="#5cc9c1" if accent else "#5A5A5A",
                activeforeground=BG if accent else FG,
            )
            b.pack(side=side, padx=padx)
            hover_bg = "#5cc9c1" if accent else "#5A5A5A"
            b.bind("<Enter>", lambda _e: b.config(bg=hover_bg) if str(b.cget("state")) != "disabled" else None)
            b.bind("<Leave>", lambda _e: b.config(bg=bg))
            return b

        _back = _btn(left_actions, "Voltar", self._go_back, fg_override=MUTED, padx=(0, 16))
        _back.bind("<Enter>", lambda _e: _back.config(bg="#5A5A5A", fg=FG))
        _back.bind("<Leave>", lambda _e: _back.config(bg=BTN_NEG, fg=MUTED))

        _reload = _btn(left_actions, "Recarregar", self._connect)
        _qa     = _btn(left_actions, "Verificar QA", self._qa_check)
        _settings = _btn(left_actions, "Configuracoes", self._open_settings)
        _pull   = _btn(right_actions, "Puxar 3D para 2D", self._pull_from_3d, accent=True, padx=(8, 0))

        self._action_buttons = [_reload, _qa, _settings, _pull]

        # ── Linha 1: separador teal ──
        tk.Frame(self, bg=ACCENT, height=2).grid(row=1, column=0, sticky="ew", padx=APP_PAD)

        # ── Linha 2: conteúdo principal ──
        content = tk.Frame(self, bg=BG)
        content.grid(row=2, column=0, sticky="nsew", padx=APP_PAD, pady=(8, APP_PAD))
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(1, weight=1)
        content.grid_rowconfigure(2, weight=0)

        # Barra de resumo
        summary = tk.Frame(content, bg=ROW)
        summary.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        summary.grid_columnconfigure(0, weight=3)
        summary.grid_columnconfigure(1, weight=1)
        summary.grid_columnconfigure(2, weight=1)
        summary.grid_columnconfigure(3, weight=1)
        summary.grid_columnconfigure(4, weight=1)
        summary.grid_columnconfigure(5, weight=0)

        self._lbl_doc = tk.Label(summary, text="Drawing: -", bg=ROW, fg=FG, font=("Segoe UI", 9, "bold"), anchor="w")
        self._lbl_doc.grid(row=0, column=0, sticky="w", padx=10, pady=7)

        self._lbl_sheets = tk.Label(summary, text="Folhas: 0", bg=ROW, fg=MUTED, font=("Segoe UI", 9), anchor="w")
        self._lbl_sheets.grid(row=0, column=1, sticky="w", padx=10, pady=7)

        self._lbl_ok = tk.Label(summary, text="OK: 0", bg=ROW, fg=OK_CLR, font=("Segoe UI", 9, "bold"), anchor="w")
        self._lbl_ok.grid(row=0, column=2, sticky="w", padx=10, pady=7)

        self._lbl_warn = tk.Label(summary, text="Avisos: 0", bg=ROW, fg=WARN, font=("Segoe UI", 9, "bold"), anchor="w")
        self._lbl_warn.grid(row=0, column=3, sticky="w", padx=10, pady=7)

        self._lbl_err = tk.Label(summary, text="Falhas: 0", bg=ROW, fg=ERR, font=("Segoe UI", 9, "bold"), anchor="w")
        self._lbl_err.grid(row=0, column=4, sticky="w", padx=10, pady=7)

        self._btn_copy_qa = tk.Button(
            summary, text="Copiar QA", command=self._copy_qa_to_clipboard,
            bg=BTN_NEG, fg=MUTED, relief="flat", font=("Segoe UI", 8, "bold"),
            padx=8, pady=4, cursor="hand2",
        )
        self._btn_copy_qa.grid(row=0, column=5, sticky="e", padx=(0, 8), pady=4)
        self._btn_copy_qa.grid_remove()

        # Área de log
        self._txt_log = scrolledtext.ScrolledText(
            content, bg=ALT, fg=FG,
            font=("Segoe UI", 9), relief="flat", wrap="word",
            spacing1=2, spacing3=2,
        )
        self._txt_log.grid(row=1, column=0, sticky="nsew")

        # Tags de log
        self._txt_log.tag_configure("section",     foreground=ACCENT,  font=("Segoe UI", 9, "bold"))
        self._txt_log.tag_configure("section_muted", foreground=MUTED, font=("Segoe UI", 8))
        self._txt_log.tag_configure("ok",           foreground=OK_CLR)
        self._txt_log.tag_configure("warn",         foreground=WARN)
        self._txt_log.tag_configure("erro",         foreground=ERR)
        self._txt_log.tag_configure("ts",           foreground=MUTED)
        self._txt_log.tag_configure("ok_icon",      foreground=OK_CLR, font=("Segoe UI", 11, "bold"))
        self._txt_log.tag_configure("warn_icon",    foreground=WARN,   font=("Segoe UI", 11, "bold"))
        self._txt_log.tag_configure("err_icon",     foreground=ERR,    font=("Segoe UI", 11, "bold"))
        self._txt_log.tag_configure("sheet_ok",     foreground=FG,     font=("Segoe UI", 9, "bold"))
        self._txt_log.tag_configure("sheet_warn",   foreground=WARN,   font=("Segoe UI", 9, "bold"))
        self._txt_log.tag_configure("sheet_err",    foreground=ERR,    font=("Segoe UI", 9, "bold"))
        self._txt_log.tag_configure("detail",       foreground=MUTED,  font=("Segoe UI", 8))
        self._txt_log.tag_configure("warn_detail",  foreground=WARN,   font=("Segoe UI", 8))
        self._txt_log.tag_configure("err_detail",   foreground=ERR,    font=("Segoe UI", 8))
        self._txt_log.tag_configure("op_label",     foreground=MUTED,  font=("Segoe UI", 8))
        self._txt_log.tag_configure("op_ok",        foreground=OK_CLR, font=("Segoe UI", 8))
        self._txt_log.tag_configure("op_warn",      foreground=WARN,   font=("Segoe UI", 8))
        self._txt_log.tag_configure("op_err",       foreground=ERR,    font=("Segoe UI", 8))
        self._txt_log.tag_configure("op_muted",     foreground=MUTED,  font=("Segoe UI", 8))
        self._txt_log.tag_configure("qa_block",     foreground="#6B6B6B", font=("Consolas", 8))
        self._txt_log.tag_configure("qa_head",      foreground=ACCENT, font=("Segoe UI", 9, "bold"))
        self._txt_log.tag_configure("qa_ok",        foreground=OK_CLR, font=("Segoe UI", 8, "bold"))
        self._txt_log.tag_configure("qa_fail",      foreground=ERR, font=("Segoe UI", 8, "bold"))
        self._txt_log.tag_configure("qa_meta",      foreground=MUTED, font=("Segoe UI", 8))
        self._txt_log.tag_configure("qa_label",     foreground="#F4C56A", font=("Segoe UI", 8, "bold"))
        self._txt_log.tag_configure("qa_expected",  foreground="#8FD3FE", font=("Consolas", 8))
        self._txt_log.tag_configure("qa_actual",    foreground="#FF8F8F", font=("Consolas", 8))
        self._txt_log.config(state="disabled")

        # Footer de atalhos
        footer = tk.Frame(content, bg=BG)
        footer.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        tk.Label(
            footer,
            text="Formato 2D",
            bg=BG, fg=MUTED, font=("Segoe UI", 8), anchor="e",
        ).pack(side="right")

    def _set_status(self, text: str, color: str = MUTED):
        self._lbl_status.config(text=text, fg=color)

    def _refresh_counters(self):
        self._lbl_ok.config(text=f"Conformes: {self._count_ok}")
        self._lbl_warn.config(text=f"Alertas: {self._count_warn}")
        self._lbl_err.config(text=f"Divergencias: {self._count_err}")

    def _log(self, level: str, message: str):
        _LOGGER.log({"ERRO": logging.ERROR, "WARN": logging.WARNING}.get(level, logging.INFO), message)
        # Durante o processamento de folha, armazena em buffer (nao exibe campo a campo)
        if self._sheet_log_buffer is not None:
            if level in ("WARN", "ERRO"):
                self._sheet_log_buffer.append((level, message))
            return

        ts = datetime.datetime.now().strftime("%H:%M:%S")
        if level == "OK":
            self._count_ok += 1
        elif level == "WARN":
            self._count_warn += 1
        elif level == "ERRO":
            self._count_err += 1

        tag = {"OK": "ok", "WARN": "warn", "ERRO": "erro"}.get(level, "")
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", f"[{ts}] ", "ts")
        self._txt_log.insert("end", f"[{level}] {message}\n", tag)
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _clear_run_state(self):
        self._count_ok = 0
        self._count_warn = 0
        self._count_err = 0
        self._refresh_counters()

    def _log_section_start(self, title: str):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        sep = "\u2501" * 60
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", f"\n{sep}\n", "section_muted")
        self._txt_log.insert("end", f"  {title}", "section")
        self._txt_log.insert("end", f"  \u00b7  {ts}\n", "section_muted")
        self._txt_log.insert("end", f"{sep}\n", "section_muted")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")

    def _log_section_end(self, summary_line: str, ok: bool = True):
        tag = "op_ok" if ok else "op_warn"
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", f"\n  {'=' * 56}\n", "section_muted")
        self._txt_log.insert("end", f"  {summary_line}\n", tag)
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")

    def _copy_qa_to_clipboard(self):
        try:
            text = self._txt_log.get("1.0", "end")
            self.clipboard_clear()
            self.clipboard_append(text)
            self._set_status("Log copiado para a area de transferencia.", OK_CLR)
        except Exception as exc:
            self._set_status(f"Falha ao copiar: {exc}", ERR)

    def _reset_temp_debug_log(self):
        self._temp_cg_debug_seen = set()
        try:
            with open(self._temp_debug_log_path, "w", encoding="utf-8") as f:
                f.write(f"=== EngetakXBP CG debug | {datetime.datetime.now().isoformat()} ===\n")
        except Exception:
            pass

    def _append_temp_debug_log(self, text: str):
        try:
            with open(self._temp_debug_log_path, "a", encoding="utf-8") as f:
                f.write(text.rstrip() + "\n")
        except Exception:
            pass

    def _log_sheet_ok(self, sheet_name: str):
        self._count_ok += 1
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", "\u2713  ", "ok_icon")
        self._txt_log.insert("end", f"{sheet_name}\n", "sheet_ok")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _log_sheet_warn(self, sheet_name: str, warns: list):
        self._count_ok += 1
        self._count_warn += len(warns)
        n = len(warns)
        suffix = "1 aviso" if n == 1 else f"{n} avisos"
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", "\u26a0  ", "warn_icon")
        self._txt_log.insert("end", f"{sheet_name}", "sheet_warn")
        self._txt_log.insert("end", f"  ({suffix})\n", "detail")
        absent = sorted(set(m for m in warns if "ausente" in m.lower()))
        other  = [m for m in warns if "ausente" not in m.lower()]
        for m in absent:
            self._txt_log.insert("end", f"     \u00b7 {m}\n", "detail")
        for m in other:
            self._txt_log.insert("end", f"     \u00b7 {m}\n", "warn_detail")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _log_sheet_result(self, sheet_name: str, summary: dict, warns: list, sheet_pos: int = 0, total: int = 0):
        """Exibe resultado detalhado por folha com cabecalho e operacoes padronizadas."""
        has_warn = bool(warns)

        self._txt_log.config(state="normal")

        # Separador visual por folha
        self._txt_log.insert("end", "  " + ("-" * 46) + "\n", "section_muted")

        # Icone e nome da folha + badge de tipo
        sheet_type = summary.get("sheet_type", "")
        sheet_type_badge = {"CONJUNTO": "[C]", "PECA": "[P]", "OXICORTE": "[O]"}.get(sheet_type, "")
        pos_prefix = f"[{sheet_pos}/{total}] " if sheet_pos and total else ""
        if has_warn:
            self._count_ok += 1
            self._count_warn += len(warns)
            self._txt_log.insert("end", "\u26a0  ", "warn_icon")
            self._txt_log.insert("end", f"{pos_prefix}{sheet_name}", "sheet_warn")
            n = len(warns)
            self._txt_log.insert("end", f"  ({n} aviso{'s' if n != 1 else ''})", "detail")
            if sheet_type_badge:
                self._txt_log.insert("end", f"  {sheet_type_badge}\n", "section_muted")
            else:
                self._txt_log.insert("end", "\n")
        else:
            self._count_ok += 1
            self._txt_log.insert("end", "\u2713  ", "ok_icon")
            self._txt_log.insert("end", f"{pos_prefix}{sheet_name}", "sheet_ok")
            if sheet_type_badge:
                self._txt_log.insert("end", f"  \u2014  OK  {sheet_type_badge}\n", "detail")
            else:
                self._txt_log.insert("end", "  \u2014  OK\n", "detail")

        # Linha de status resumido
        self._txt_log.insert("end", "     Status       ", "op_label")
        if has_warn:
            self._txt_log.insert("end", "concluida com avisos\n", "op_warn")
        else:
            self._txt_log.insert("end", "concluida sem avisos\n", "op_ok")

        # Linha do documento 3D
        doc3d_name = summary.get("doc3d_name", "")
        if doc3d_name:
            self._txt_log.insert("end", "     3D           ", "op_label")
            self._txt_log.insert("end", f"{doc3d_name}\n", "op_muted")
        elif summary.get("without_3d_view"):
            self._txt_log.insert("end", "     3D           ", "op_label")
            self._txt_log.insert("end", "sem vista da peca (desenho colado na Main View); dados do conjunto\n", "op_muted")

        group_side_mode = str(summary.get("group_side_mode", "")).strip()
        if group_side_mode:
            self._txt_log.insert("end", "     Lado grupo   ", "op_label")
            self._txt_log.insert("end", f"{group_side_mode}\n", "op_muted")

        # Plaquetas
        plates = summary.get("plates", {})
        for side_key, label in (("d", "Plaqueta D    "), ("s", "Plaqueta S    ")):
            status = plates.get(side_key)
            if status is None:
                continue
            self._txt_log.insert("end", f"     {label}", "op_label")
            if status == "inserida":
                self._txt_log.insert("end", "\u2713 inserida\n", "op_ok")
            elif status == "atualizada":
                self._txt_log.insert("end", "\u2713 ja presente, atualizada\n", "op_ok")
            elif status == "ignorada":
                self._txt_log.insert("end", "\u2013 lado ausente no 3D\n", "op_muted")
            else:
                self._txt_log.insert("end", f"\u2717 {status}\n", "op_err")

        # Rugosidade
        roughness = summary.get("roughness")
        self._txt_log.insert("end", "     Rugosidade   ", "op_label")
        if roughness is None and sheet_type != "PECA":
            self._txt_log.insert("end", "- nao aplicavel para este tipo de folha\n", "op_muted")
        elif roughness is not None:
            status = roughness.get("status", "")
            val = roughness.get("value", "")
            comp = roughness.get("component", "")
            if status in ("inserida", "substituida"):
                self._txt_log.insert("end", f"\u2713 {val}", "op_ok")
                if comp:
                    tag = "op_warn" if status == "substituida" else "op_muted"
                    label = f"  \u2192  {comp} (substituiu)\n" if status == "substituida" else f"  \u2192  {comp}\n"
                    self._txt_log.insert("end", label, tag)
                else:
                    self._txt_log.insert("end", "\n")
            elif status == "ja_correta":
                self._txt_log.insert("end", f"\u2713 ja correta  \u2014  {comp}\n", "op_muted")
            elif status == "sem_parametro":
                self._txt_log.insert("end", "- parametro ausente no 3D\n", "op_muted")
            elif status == "sem_componente":
                self._txt_log.insert("end", f"\u26a0 '{val}' sem componente correspondente\n", "op_warn")
            else:
                self._txt_log.insert("end", f"\u2717 {status}\n", "op_err")
        else:
            self._txt_log.insert("end", "- sem alteracoes\n", "op_muted")

        # Fix/Mov
        fix_mov = summary.get("fix_mov")
        self._txt_log.insert("end", "     Fix/Mov      ", "op_label")
        if fix_mov is None and sheet_type != "CONJUNTO":
            self._txt_log.insert("end", "- nao aplicavel para este tipo de folha\n", "op_muted")
        elif fix_mov is not None:
            status = fix_mov.get("status", "")
            val = fix_mov.get("value", "")
            comp = fix_mov.get("component", "")
            if status in ("inserida", "substituida"):
                self._txt_log.insert("end", f"\u2713 {val}", "op_ok")
                if comp:
                    tag = "op_warn" if status == "substituida" else "op_muted"
                    label = f"  \u2192  {comp} (substituiu)\n" if status == "substituida" else f"  \u2192  {comp}\n"
                    self._txt_log.insert("end", label, tag)
                else:
                    self._txt_log.insert("end", "\n")
            elif status == "ja_correta":
                self._txt_log.insert("end", f"\u2713 ja correta  \u2014  {comp}\n", "op_muted")
            elif status == "sem_parametro":
                self._txt_log.insert("end", "- parametro ausente no 3D\n", "op_muted")
            elif status == "valor_invalido":
                self._txt_log.insert("end", f"\u26a0 '{val}' invalido \u2014 esperado FIX ou MOV\n", "op_warn")
            else:
                self._txt_log.insert("end", f"\u2717 {status}\n", "op_err")
        else:
            self._txt_log.insert("end", "- sem alteracoes\n", "op_muted")

        # Campos escritos
        fields_written = summary.get("fields_written", 0)
        self._txt_log.insert("end", "     Campos        ", "op_label")
        if fields_written > 0:
            self._txt_log.insert("end", f"{fields_written} preenchido{'s' if fields_written != 1 else ''}\n", "op_ok")
        else:
            self._txt_log.insert("end", "nenhum campo escrito\n", "op_muted")

        # Avisos
        for w in sorted(set(warns)):
            tag = "op_err" if ("falha" in w.lower() or "erro" in w.lower()) else "op_warn"
            self._txt_log.insert("end", f"     \u26a0 {w}\n", tag)

        self._txt_log.insert("end", "\n")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _log_sheet_skipped(self, sheet_name: str, doc_name: str, reason: str, sheet_pos: int = 0, total: int = 0):
        """Folha nao preenchida porque o 3D ligado tem nome fora do padrao."""
        self._count_warn += 1
        _LOGGER.warning("Folha %s nao preenchida: %s (%s)", sheet_name, doc_name, reason)
        pos_prefix = f"[{sheet_pos}/{total}] " if sheet_pos and total else ""
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", "  " + ("-" * 46) + "\n", "section_muted")
        self._txt_log.insert("end", "\u26a0  ", "warn_icon")
        self._txt_log.insert("end", f"{pos_prefix}{sheet_name}\n", "sheet_warn")
        self._txt_log.insert("end", "     Status       ", "op_label")
        self._txt_log.insert("end", "nao preenchida (nome 3D fora do padrao)\n", "op_warn")
        self._txt_log.insert("end", "     Doc 3D       ", "op_label")
        self._txt_log.insert("end", f"{doc_name}\n", "op_muted")
        self._txt_log.insert("end", "     Motivo       ", "op_label")
        self._txt_log.insert("end", f"{reason}\n", "op_warn")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _log_sheet_error(self, sheet_name: str, msg: str):
        self._count_err += 1
        clean = re.sub(r'^\[.*?\]\s*', '', str(msg)).strip()
        if "Nenhuma vista generativa" in clean:
            clean = "Nenhuma vista 3D associada nesta folha."
        elif "Referencia 3D indisponivel" in clean:
            clean = "Referencia 3D indisponivel \u2014 verifique se o arquivo 3D esta aberto."
        elif "Analyze indisponivel" in clean:
            clean = "Nao foi possivel ler peso/CG do CATIA."
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", "  " + ("-" * 56) + "\n", "qa_block")
        self._txt_log.insert("end", "\u2717  ", "err_icon")
        self._txt_log.insert("end", f"{sheet_name}\n", "sheet_err")
        self._txt_log.insert("end", "     Resultado    ", "op_label")
        self._txt_log.insert("end", "erro de execucao no QA\n", "qa_fail")
        self._txt_log.insert("end", f"     {clean}\n", "err_detail")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _log_qa_sheet_ok(self, sheet_name: str, n_checked: int = 0, sheet_pos: int = 0, total: int = 0, sheet_type: str = ""):
        self._count_ok += 1
        self._txt_log.config(state="normal")
        badge = {"CONJUNTO": "[C]", "PECA": "[P]", "OXICORTE": "[O]"}.get(sheet_type, "")
        prefix = f"[{sheet_pos}/{total}] " if sheet_pos and total else ""
        self._txt_log.insert("end", "  " + ("-" * 56) + "\n", "qa_block")
        self._txt_log.insert("end", "\u2713  ", "ok_icon")
        self._txt_log.insert("end", f"{prefix}{sheet_name}", "sheet_ok")
        if badge:
            self._txt_log.insert("end", f"  {badge}", "qa_meta")
        self._txt_log.insert("end", "\n", "qa_meta")
        self._txt_log.insert("end", "     Resultado    ", "op_label")
        self._txt_log.insert("end", "QA conforme\n", "qa_ok")
        self._txt_log.insert("end", "     Campos       ", "op_label")
        self._txt_log.insert("end", f"{n_checked} validado{'s' if n_checked != 1 else ''}\n", "qa_meta")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _log_qa_sheet_fail(self, sheet_name: str, mismatches: list, sheet_pos: int = 0, total: int = 0, sheet_type: str = ""):
        self._count_err += 1
        self._count_warn += len(mismatches)
        unique_mismatches = []
        seen = set()
        for item in mismatches:
            if item in seen:
                continue
            seen.add(item)
            unique_mismatches.append(item)
        n = len(unique_mismatches)
        suffix = "1 diferenca" if n == 1 else f"{n} diferencas"
        self._txt_log.config(state="normal")
        badge = {"CONJUNTO": "[C]", "PECA": "[P]", "OXICORTE": "[O]"}.get(sheet_type, "")
        prefix = f"[{sheet_pos}/{total}] " if sheet_pos and total else ""
        self._txt_log.insert("end", "  " + ("-" * 56) + "\n", "qa_block")
        self._txt_log.insert("end", "\u2717  ", "err_icon")
        self._txt_log.insert("end", f"{prefix}{sheet_name}", "sheet_err")
        if badge:
            self._txt_log.insert("end", f"  {badge}", "qa_meta")
        self._txt_log.insert("end", "\n", "qa_meta")
        self._txt_log.insert("end", "     Resultado    ", "op_label")
        self._txt_log.insert("end", f"QA com {suffix}\n", "qa_fail")
        for field_key, expected, actual in unique_mismatches:
            # Formato especial para checks de presenca (rugosidade, plaquetas)
            if field_key.startswith("[CHECK]"):
                label = field_key[7:].strip()
            else:
                comp_part, _, prop_part = field_key.partition(".")
                comp_label = comp_part.replace("comp-", "").replace("-", " ").upper()
                prop_label = prop_part.replace("txt-", "").replace("-", " ")
                label = f"{comp_label} / {prop_label}"
            self._txt_log.insert("end", f"     \u00b7 {label}\n", "qa_label")
            self._txt_log.insert("end", f"       esperado   {expected}\n", "qa_expected")
            self._txt_log.insert("end", f"       encontrado {actual}\n", "qa_actual")
            self._txt_log.insert("end", "\n", "qa_meta")
        self._txt_log.see("end")
        self._txt_log.config(state="disabled")
        self._refresh_counters()

    def _sheet_type_of(self, lin: int) -> str:
        sheet_type = next((str(s.get("type", "")) for s in self._sheets if int(s.get("lin", -1)) == int(lin)), "")
        if sheet_type in _SHEET_TYPES:
            return sheet_type
        return _detect_sheet_type(self._doc, lin)

    def _sheet_3d_source(self, lin: int, sheet_name: str, sheet_type: str, group_context: dict):
        """Retorna (root_obj, doc3d, sem_vista_3d) para a folha.

        Folha de oxicorte pode nao ter vista da peca: o projetista copia as linhas
        da chapa desdobrada no ZW e cola na Main View. Nesse caso nao ha 3D ligado
        a folha, e os dados vem do conjunto (a legenda de corte le o nome do conjunto).
        """
        root_obj, doc3d, err = get_3d_root_for_sheet(self._catia, self._doc, lin)
        if root_obj is not None:
            return root_obj, doc3d, False
        if sheet_type == "OXICORTE":
            if group_context and group_context.get("root_obj") is not None:
                return group_context["root_obj"], group_context.get("doc3d"), True
            raise RuntimeError(
                f"[{sheet_name}] Folha de oxicorte sem vista 3D e sem folha de conjunto com 3D aberto; "
                "nao ha de onde ler os dados. Abra o conjunto 3D (so um conjunto aberto) ou inclua a folha de conjunto."
            )
        raise RuntimeError(f"[{sheet_name}] {err}")

    def _count_qa_fields(self, lin: int, sheet_name: str, sheet_pos: int, group_context: dict, group_label_cache: dict = None) -> int:
        """Retorna o total de campos verificados nesta folha para exibir no log."""
        if group_label_cache is None:
            group_label_cache = {}
        try:
            _sheet_type = self._sheet_type_of(lin)
            root_obj, doc3d, _ = self._sheet_3d_source(lin, sheet_name, _sheet_type, group_context)
            sheet = self._doc.Sheets.Item(lin)
            total_sheets = len(self._sheets)
            count = 0
            for comp_cfg in _cfg_component_mappings():
                component = str(comp_cfg.get("component", "")).strip()
                if not _component_applies_to_sheet(comp_cfg, _sheet_type):
                    continue
                for mapping in (comp_cfg.get("field_mappings") or []):
                    prop_name = str(mapping.get("property", "")).strip()
                    source = mapping.get("source") or {}
                    try:
                        _per_sheet = {"txt-sheet", "txt-total-sheet"}
                        if (_sheet_type != "CONJUNTO"
                                and component == "comp-label-ass"
                                and group_label_cache
                                and prop_name not in _per_sheet
                                and prop_name in group_label_cache):
                            val = group_label_cache[prop_name]
                        else:
                            val = self._resolve_mapping_value(root_obj, sheet, sheet_name, source, sheet_pos, total_sheets, doc3d, group_context)
                        if val:
                            count += 1
                    except Exception:
                        pass
            return count
        except Exception:
            return 0

    def _qa_check_sheet(self, lin: int, sheet_name: str, sheet_pos: int = None, group_context: dict = None, group_label_cache: dict = None) -> list:
        """Retorna lista de (field_key, esperado, encontrado) para cada discrepancia."""
        if group_context is None:
            group_context = {}
        if group_label_cache is None:
            group_label_cache = {}
        _sheet_type_qa = self._sheet_type_of(lin)
        root_obj, doc3d, _ = self._sheet_3d_source(lin, sheet_name, _sheet_type_qa, group_context)
        try:
            sheet = self._doc.Sheets.Item(lin)
        except Exception as exc:
            raise RuntimeError(f"[{sheet_name}] {exc}")

        write_views = _cfg_write_view_order()
        total_sheets = len(self._sheets)
        display_lin = sheet_pos if sheet_pos is not None else lin
        mismatches = []

        # ---- 1. Classificacao e marcador esperado ----
        # Usa o tipo pre-classificado se disponivel
        _is_conjunto_qa  = (_sheet_type_qa == "CONJUNTO")
        _is_peca_qa      = (_sheet_type_qa == "PECA")
        _is_oxicorte_qa  = (_sheet_type_qa == "OXICORTE")

        expected_markers = _sheet_type_expected_markers(_sheet_type_qa)
        if expected_markers:
            has_marker = any(
                _find_instance_in_sheet(self._doc, lin, marker) is not None
                for marker in expected_markers
            )
            if not has_marker:
                mismatches.append((
                    "[CHECK] Marcador tipo folha",
                    f"um de: {', '.join(expected_markers)}",
                    "[nao encontrado na folha]",
                ))

        # ---- 2. Campos de texto e alinhamento (mapeamentos do perfil) ----
        for comp_cfg in _cfg_component_mappings():
            component = str(comp_cfg.get("component", "")).strip()
            skip_if_not_found = bool(comp_cfg.get("skip_if_not_found", False))

            if not _component_applies_to_sheet(comp_cfg, _sheet_type_qa):
                continue
            if skip_if_not_found and _find_instance_in_sheet(self._doc, lin, component, exact=True) is None:
                continue

            for mapping in (comp_cfg.get("field_mappings") or []):
                prop_name = str(mapping.get("property", "")).strip()
                source = mapping.get("source") or {}
                try:
                    _per_sheet = {"txt-sheet", "txt-total-sheet", "txt-scale"}
                    if (_sheet_type_qa != "CONJUNTO"
                            and component == "comp-label-ass"
                            and group_label_cache
                            and prop_name not in _per_sheet
                            and prop_name in group_label_cache):
                        expected = group_label_cache[prop_name]
                    else:
                        expected = self._resolve_mapping_value(root_obj, sheet, sheet_name, source, display_lin, total_sheets, doc3d, group_context)
                except Exception as exc:
                    mismatches.append((
                        f"{component}.{prop_name}",
                        "[valor esperado pela regra]",
                        f"[erro ao resolver: {exc}]",
                    ))
                    continue
                actual = get_field_any_view(self._doc, lin, component, prop_name, preferred_views=write_views)
                if actual is None:
                    if not skip_if_not_found:
                        mismatches.append((f"{component}.{prop_name}", expected, "[campo ausente no desenho]"))
                elif actual != expected:
                    mismatches.append((f"{component}.{prop_name}", expected, actual))

            for mapping in (comp_cfg.get("justification_mappings") or []):
                prop_name = str(mapping.get("property", "")).strip()
                source = mapping.get("source") or {}
                try:
                    raw = self._resolve_mapping_value(root_obj, sheet, sheet_name, source, display_lin, total_sheets, doc3d, group_context)
                except Exception as exc:
                    mismatches.append((
                        f"{component}.{prop_name} [alinhamento]",
                        "[valor esperado pela regra]",
                        f"[erro ao resolver: {exc}]",
                    ))
                    continue
                if raw == "":
                    continue
                try:
                    expected_j = int(raw)
                except ValueError:
                    continue
                actual_j = get_justification_any_view(self._doc, lin, component, prop_name, preferred_views=write_views)
                lbl = {0: "LEFT", 1: "CENTER", 2: "RIGHT"}
                if actual_j is None:
                    if not skip_if_not_found:
                        mismatches.append((f"{component}.{prop_name} [alinhamento]", lbl.get(expected_j, str(expected_j)), "[campo ausente]"))
                elif actual_j != expected_j:
                    mismatches.append((f"{component}.{prop_name} [alinhamento]", lbl.get(expected_j, str(expected_j)), lbl.get(actual_j, str(actual_j))))

        # ---- 3. Rugosidade (comp-roughness-N no Background View) ----
        try:
            found_roughness_list = _list_roughness_instances(self._doc, lin)
            found_roughness = found_roughness_list[0] if found_roughness_list else None

            if _is_peca_qa:
                roughness_raw = self._cached_param_get(root_obj, doc3d, "-RUGOSIDADE")
                if roughness_raw:
                    expected_roughness = _get_roughness_component_for_value(str(roughness_raw).strip())
                    if not expected_roughness:
                        mismatches.append(("[CHECK] Rugosidade", "componente mapeado no standard", f"[sem mapeamento para '{roughness_raw}']"))
                    elif len(found_roughness_list) > 1:
                        mismatches.append(("[CHECK] Rugosidade", f"apenas 1 instancia de {expected_roughness}", ", ".join(found_roughness_list)))
                    elif found_roughness is None:
                        mismatches.append(("[CHECK] Rugosidade", expected_roughness, "[nao inserida]"))
                    else:
                        exp_low = expected_roughness.lower()
                        found_low = found_roughness.lower()
                        if not (found_low == exp_low or found_low.startswith(exp_low + ".")):
                            mismatches.append(("[CHECK] Rugosidade", expected_roughness, found_roughness))
                elif found_roughness is not None:
                    mismatches.append(("[CHECK] Rugosidade", "[sem componente quando -RUGOSIDADE vazio]", found_roughness))
            elif found_roughness is not None:
                mismatches.append(("[CHECK] Rugosidade", "[nao aplicavel nesta folha]", found_roughness))
        except Exception as exc:
            mismatches.append(("[CHECK] Rugosidade", "[validacao executada]", f"[erro: {exc}]"))

        if _is_peca_qa:
            standard = load_company_standard()
            for family, parameter in (("surface", "-TRAT. SUPERFICIAL"), ("roughness", "-RUGOSIDADE")):
                try:
                    raw = self._cached_param_get(root_obj, doc3d, parameter)
                    if raw is None:
                        raise RuntimeError(f"Parametro {parameter} ausente.")
                    value = str(raw).strip()
                    if family == "surface":
                        names = list(standard["surface_treatments"])
                        expected = surface_component(value, standard) if value else None
                    else:
                        names = [entry["name"] for entry in standard["roughness_components"]]
                        expected = _get_roughness_component_for_value(value) if value else None
                    if value and not expected:
                        raise RuntimeError(f"Sem componente mapeado para {value!r}.")
                    coordinates = _component_xy(family, sheet) if expected else None
                    mismatches.extend(_visual_mismatches(self._doc, lin, names, expected, coordinates))
                except Exception as exc:
                    mismatches.append((f"[CHECK] {family}", "regra XBP valida", str(exc)))

        # ---- 4. Fix/Mov (comp-fix ou comp-mov no Background View) ----
        try:
            found_fix_mov_list = _list_fix_mov_instances(self._doc, lin)
            found_fix_mov = found_fix_mov_list[0] if found_fix_mov_list else None

            if _is_conjunto_qa:
                fix_mov_raw = self._cached_param_get(root_obj, doc3d, "-FIXO OU MOVEL")
                if not fix_mov_raw and group_context:
                    fix_mov_raw = self._cached_param_get(group_context.get("root_obj"), group_context.get("doc3d"), "-FIXO OU MOVEL")

                if fix_mov_raw:
                    val_up = str(fix_mov_raw).strip().upper()
                    if val_up in ("FIX", "MOV"):
                        expected_comp = f"comp-{val_up.lower()}"
                        if len(found_fix_mov_list) > 1:
                            mismatches.append(("[CHECK] Fix/Mov", f"apenas 1 instancia de {expected_comp}", ", ".join(found_fix_mov_list)))
                        elif found_fix_mov is None:
                            mismatches.append(("[CHECK] Fix/Mov", expected_comp, "[nao inserido]"))
                        elif expected_comp not in found_fix_mov.lower():
                            mismatches.append(("[CHECK] Fix/Mov", expected_comp, found_fix_mov))
                    else:
                        mismatches.append(("[CHECK] Fix/Mov", "FIX ou MOV", val_up))
                elif found_fix_mov is not None:
                    mismatches.append(("[CHECK] Fix/Mov", "[sem componente quando parametro vazio]", found_fix_mov))
            elif found_fix_mov is not None:
                mismatches.append(("[CHECK] Fix/Mov", "[nao aplicavel nesta folha]", found_fix_mov))
        except Exception as exc:
            mismatches.append(("[CHECK] Fix/Mov", "[validacao executada]", f"[erro: {exc}]"))

        # ---- 5. Plaquetas de identificacao (comp-plate-d/s no Background View) ----
        try:
            doc_name = str(doc3d.Name) if doc3d is not None else ""
        except Exception:
            doc_name = ""
        parsed = _parse_doc_name(doc_name)
        if _is_conjunto_qa and parsed is None:
            mismatches.append(("[CHECK] Nome 3D para regras de grupo", "nome no padrao 281/XBP", doc_name or "[vazio]"))

        if _is_conjunto_qa and parsed is not None:
            try:
                bg = _get_background_view(sheet)
                bg_comp_names = set()
                if bg:
                    for comp in _iter(bg.Components):
                        try:
                            bg_comp_names.add(comp.Name.lower())
                        except Exception:
                            continue
            except Exception:
                bg_comp_names = set()

            is_z_only = bool(parsed.get("has_z") and not parsed.get("has_d") and not parsed.get("has_s"))
            expected_plate_d = bool(parsed.get("has_d") or is_z_only)
            expected_plate_s = bool(parsed.get("has_s") and not is_z_only)

            found_plate_d = [n for n in bg_comp_names if "comp-plate-d" in n]
            found_plate_s = [n for n in bg_comp_names if "comp-plate-s" in n]

            if expected_plate_d and not found_plate_d:
                mismatches.append(("[CHECK] Plaqueta D", "comp-plate-d", "[nao inserida]"))
            if not expected_plate_d and found_plate_d:
                mismatches.append(("[CHECK] Plaqueta D", "[nao aplicavel nesta folha]", ", ".join(sorted(found_plate_d))))

            if expected_plate_s and not found_plate_s:
                mismatches.append(("[CHECK] Plaqueta S", "comp-plate-s", "[nao inserida]"))
            if not expected_plate_s and found_plate_s:
                expected_msg = "[ausente para grupo Z]" if is_z_only else "[nao aplicavel nesta folha]"
                mismatches.append(("[CHECK] Plaqueta S", expected_msg, ", ".join(sorted(found_plate_s))))

        # ---- 6. Regras de negocio de material (somente PECA) ----
        if _is_peca_qa:
            material_val = self._cached_param_get(root_obj, doc3d, "-MATERIAL")
            if material_val is None and group_context:
                material_val = self._cached_param_get(group_context.get("root_obj"), group_context.get("doc3d"), "-MATERIAL")
            material_norm = _norm_upper(material_val)

            if material_norm:
                for rule in _cfg_material_restrictions():
                    mats = {_norm_upper(m) for m in (rule.get("materials") or []) if _norm_upper(m)}
                    block_params = [str(p).strip() for p in (rule.get("block_params") or []) if str(p).strip()]
                    if material_norm not in mats:
                        continue
                    for param_name in block_params:
                        cur_val = self._cached_param_get(root_obj, doc3d, param_name)
                        if cur_val is None and group_context:
                            cur_val = self._cached_param_get(group_context.get("root_obj"), group_context.get("doc3d"), param_name)
                        if str(cur_val or "").strip():
                            mismatches.append((
                                f"[CHECK] Regra Material ({material_norm})",
                                f"{param_name} vazio",
                                str(cur_val).strip(),
                            ))

                for rule in _cfg_material_defaults():
                    mats = {_norm_upper(m) for m in (rule.get("materials") or []) if _norm_upper(m)}
                    defaults = rule.get("defaults") or {}
                    if material_norm not in mats or not isinstance(defaults, dict):
                        continue
                    for param_name, expected_default in defaults.items():
                        pname = str(param_name).strip()
                        if not pname:
                            continue
                        exp = str(expected_default or "").strip()
                        cur_val = self._cached_param_get(root_obj, doc3d, pname)
                        if cur_val is None and group_context:
                            cur_val = self._cached_param_get(group_context.get("root_obj"), group_context.get("doc3d"), pname)
                        cur = str(cur_val or "").strip()
                        if cur != exp:
                            mismatches.append((
                                f"[CHECK] Default Material ({material_norm})",
                                f"{pname} = {exp}",
                                cur or "[vazio]",
                            ))

        return mismatches

    def _qa_check(self):
        if self._is_busy:
            return
        if self._doc is None:
            messagebox.showerror("EngetakXBP", "Conecte primeiro em um .CATDrawing ativo.")
            return
        if not self._sheets:
            messagebox.showinfo("EngetakXBP", "Nenhuma folha valida para verificar.")
            return

        self._txt_log.config(state="normal")
        self._txt_log.delete("1.0", "end")
        self._txt_log.config(state="disabled")
        self._clear_run_state()
        self._btn_copy_qa.grid_remove()
        total = len(self._sheets)

        self._log_section_start(f"VERIFICAR QA  \u00b7  {total} folha(s)")
        self._txt_log.config(state="normal")
        self._txt_log.insert("end", "  Legenda: [C] Conjunto  [P] Peca  [O] Oxicorte\n", "qa_meta")
        self._txt_log.insert("end", "  Cada bloco mostra o resultado da folha e, se houver falha, o esperado x encontrado.\n\n", "qa_meta")
        self._txt_log.config(state="disabled")
        self._begin_busy("Classificando folhas...", determinate=False)

        # Pre-passo: classifica folhas e coleta group_context
        self._3d_params_cache = {}
        group_context = self._classify_all_sheets()
        group_label_cache = {}
        group_sheet = next((s for s in self._sheets if s.get("type") == "CONJUNTO"), None)
        if group_sheet is not None:
            try:
                group_label_cache = _read_group_label_cache(
                    self._doc,
                    int(group_sheet["lin"]),
                    _cfg_write_view_order(),
                )
            except Exception:
                group_label_cache = {}

        self._progress.stop()
        self._progress.configure(mode="determinate", maximum=max(1, total), value=0)

        total_ok = 0
        total_fail = 0
        try:
            for sheet_pos, sheet_info in enumerate(self._sheets, 1):
                lin = sheet_info["lin"]
                sname = sheet_info["name"]
                self._step_busy(sheet_pos, f"QA {sheet_pos}/{total}: {sname}")

                self._sheet_log_buffer = []
                try:
                    mismatches = self._qa_check_sheet(lin, sname, sheet_pos, group_context, group_label_cache)
                    n_checked = self._count_qa_fields(lin, sname, sheet_pos, group_context, group_label_cache)
                    sheet_type = str(sheet_info.get("type", "") or "")
                    if mismatches:
                        total_fail += 1
                        self._log_qa_sheet_fail(sname, mismatches, sheet_pos, total, sheet_type)
                    else:
                        total_ok += 1
                        self._log_qa_sheet_ok(sname, n_checked, sheet_pos, total, sheet_type)
                except Exception as exc:
                    total_fail += 1
                    self._log_sheet_error(sname, str(exc))
                finally:
                    self._sheet_log_buffer = None
        finally:
            self._end_busy()

        if total_fail == 0:
            summary = f"\u2713 {total_ok} folha(s) conforme — QA aprovado"
            self._log_section_end(summary, ok=True)
            self._set_status(summary, OK_CLR)
        else:
            summary = f"{total_ok} conforme(s)  \u00b7  {total_fail} com diferenca(s)"
            self._log_section_end(summary, ok=False)
            self._set_status(f"QA concluido \u2014 {summary}", WARN)

        self._btn_copy_qa.grid()

    def _connect(self):
        if self._is_busy:
            return
        self._doc = None
        self._sheets = []
        self._begin_busy("Conectando ao CATIA...", determinate=False)
        try:
            if PROFILE_2D_ERROR:
                self._set_status("Perfil 2D invalido.", ERR)
                self._log("ERRO", f"Perfil 2D invalido: {PROFILE_2D_ERROR}")
                return

            if SETTINGS_ERROR:
                self._log("WARN", f"Configuracoes do usuario ignoradas, usando os padroes da empresa. {SETTINGS_ERROR}")

            if not HAS_COM:
                self._set_status("pywin32 nao instalado.", ERR)
                self._log("ERRO", "pywin32 nao instalado. Execute: pip install pywin32")
                return

            try:
                self._catia = win32.GetActiveObject("CATIA.Application")
            except Exception:
                self._set_status("CATIA nao encontrado.", ERR)
                self._log("ERRO", "CATIA nao encontrado. Abra o CATIA com um .CATDrawing ativo.")
                return

            try:
                doc = self._catia.ActiveDocument
                if not str(doc.Name).lower().endswith(".catdrawing"):
                    raise ValueError("documento ativo nao e CATDrawing")
                self._doc = doc
            except Exception as exc:
                self._set_status("Documento ativo invalido.", ERR)
                self._log("ERRO", f"Documento ativo nao e .CATDrawing: {exc}")
                return

            self._scan_sheets()
            self._lbl_doc.config(text=f"Drawing: {self._doc.Name}")
            self._lbl_sheets.config(text=f"Folhas: {len(self._sheets)}")
            self._set_status("Conectado ao CATIA.", OK_CLR)
            self._log("OK", f"Conectado ao drawing {self._doc.Name} com {len(self._sheets)} folha(s) valida(s).")
        finally:
            self._end_busy()

    def _scan_sheets(self):
        self._sheets = []
        if self._doc is None:
            return

        try:
            total = int(self._doc.Sheets.Count)
        except Exception:
            return

        for idx in range(1, total + 1):
            try:
                sheet = self._doc.Sheets.Item(idx)
                name = str(sheet.Name)
            except Exception:
                name = f"Folha {idx}"

            if name.strip().upper() in _cfg_ignored_sheets():
                continue

            self._sheets.append({
                "lin": idx,
                "name": name,
                "type": "",
                "doc3d_name": "",
                "group_side_mode": "",
            })

    def _classify_all_sheets(self) -> dict:
        """Classifica todas as folhas como CONJUNTO, PECA ou OXICORTE.
        Popula sheet_info['type'] e sheet_info['doc3d_name'].
        Retorna group_context do primeiro CONJUNTO encontrado.
        Nao ativa nenhuma folha (sem sheet.Activate).
        """
        drawing_base = os.path.splitext(str(self._doc.Name))[0]
        group_context = {}

        for sheet_info in self._sheets:
            lin = sheet_info["lin"]
            doc3d_name = ""
            root_obj = None
            d3d_obj = None

            # Detecta o doc3d da folha via GenerativeBehavior (sem Activate)
            try:
                sheet = self._doc.Sheets.Item(lin)
                for vi in range(1, int(sheet.Views.Count) + 1):
                    try:
                        view = sheet.Views.Item(vi)
                        d = view.GenerativeBehavior.Document
                        if d is not None:
                            doc3d_name = str(d.Name)
                            d3d_obj = d
                            # Tenta obter root_obj (Product ou Part)
                            try:
                                n_low = doc3d_name.lower()
                                if n_low.endswith(".catproduct"):
                                    root_obj = d.Product
                                elif n_low.endswith(".catpart"):
                                    root_obj = d.Part
                            except Exception:
                                pass
                            break
                    except Exception:
                        continue
            except Exception:
                pass

            sheet_info["doc3d_name"] = doc3d_name
            sheet_info["type"] = _detect_sheet_type(self._doc, lin, doc3d_name, drawing_base)
            parsed = _parse_doc_name(doc3d_name) if doc3d_name else None
            sheet_info["group_side_mode"] = _group_side_mode(parsed)

            # Cacheia todos os parametros do doc 3D desta folha (leitura unica por doc)
            if root_obj is not None and doc3d_name:
                _cache_key = os.path.splitext(doc3d_name)[0].lower()
                if _cache_key not in self._3d_params_cache:
                    self._3d_params_cache[_cache_key] = self._dump_all_params(root_obj)

            # Popula group_context com o primeiro CONJUNTO encontrado
            if not group_context and sheet_info["type"] == "CONJUNTO" and d3d_obj is not None and root_obj is not None:
                group_context = {"root_obj": root_obj, "doc3d": d3d_obj, "doc_name": doc3d_name}

        # Desenho sem folha de conjunto (ex.: so oxicorte): usa o conjunto aberto no CATIA.
        if not group_context and any(s.get("type") == "OXICORTE" for s in self._sheets):
            group_doc = _find_open_group(self._catia)
            if group_doc is not None:
                try:
                    group_context = {"root_obj": group_doc.Product, "doc3d": group_doc, "doc_name": str(group_doc.Name)}
                    self._log("INFO", f"Sem folha de conjunto; usando o conjunto aberto {group_doc.Name}.")
                except Exception:
                    group_context = {}

        return group_context

    def _dump_all_params(self, root_obj) -> dict:
        """Enumera TODOS os parametros de um root_obj CATIA e retorna {param_name: value}.

        Percorre Parameters e UserRefProperties tanto do objeto quanto do ReferenceProduct.
        Armazena pelo nome local do parametro (param.Name) e tambem pelo ultimo segmento
        apos '\' — pois em alguns ambientes CATIA o .Name retorna o path completo.
        """
        result = {}
        for target in _param_targets(root_obj):
            for coll_name in ("Parameters", "UserRefProperties"):
                try:
                    coll = getattr(target, coll_name)
                    count = int(coll.Count)
                    for i in range(1, count + 1):
                        try:
                            param = coll.Item(i)
                            full_name = str(param.Name)
                            val = param.Value
                            if val is None:
                                continue
                            text = str(val).strip()
                            if not text:
                                continue
                            # Armazena pelo nome completo
                            if full_name not in result:
                                result[full_name] = text
                            # Armazena tambem pelo ultimo segmento (ex: "Set.1\-RUG" -> "-RUG")
                            short = full_name.rsplit("\\", 1)[-1]
                            if short != full_name and short not in result:
                                result[short] = text
                        except Exception:
                            continue
                except Exception:
                    pass
        return result

    def _cached_param_get(self, root_obj, doc3d, param_name: str):
        """Le um parametro do 3D: consulta o cache primeiro, cai em catia_get como fallback.

        Retorna o valor (str) se encontrado, None se nao encontrado em nenhuma fonte,
        ou '' se encontrado mas vazio (replicando o comportamento de catia_get).
        """
        if self._3d_params_cache and doc3d is not None:
            try:
                cache_key = os.path.splitext(str(doc3d.Name))[0].lower()
                entry = self._3d_params_cache.get(cache_key)
                if entry is not None:
                    val = entry.get(param_name)
                    if val is not None:
                        return val
                    # Tambem tenta pelo ultimo segmento do param_name (defensivo)
                    short = param_name.rsplit("\\", 1)[-1]
                    if short != param_name:
                        val = entry.get(short)
                        if val is not None:
                            return val
                    # Parametro nao encontrado no cache desta doc — retorna '' (vazio conhecido)
                    return ""
            except Exception:
                pass
        return catia_get(root_obj, param_name)

    def _filter_expected_warnings(self, summary: dict, warns: list) -> list:
        """Remove avisos esperados pelo estado final da folha para reduzir ruido no log."""
        if not warns:
            return []
        filtered = []
        plates = summary.get("plates") or {}
        plate_s_removed = str(plates.get("s", "")).lower() == "removida"
        plate_d_removed = str(plates.get("d", "")).lower() == "removida"

        for msg in warns:
            low = str(msg).lower()
            if plate_s_removed and "componente 'comp-plate-s' ausente" in low:
                continue
            if plate_d_removed and "componente 'comp-plate-d' ausente" in low:
                continue
            filtered.append(msg)
        return filtered

    def _rename_sheets_fiat(self, plan=None) -> int:
        """Renomeia folhas no padrao FIAT: XX_COMPL (grupo) e XX_PARTI (peca/oxicorte).

        Regras:
        - CONJUNTO -> COMPL
        - PECA e OXICORTE -> PARTI
        - numeracao sequencial inicia em 01 e conta so as folhas reconhecidas
        - nunca renomeia a folha DETAIL
        - se a troca final falhar, a folha volta ao nome original
        """
        if self._doc is None or not self._sheets:
            return 0
        rename_plan = plan if plan is not None else _plan_fiat_renames(self._doc, self._sheets, self._log)
        if not rename_plan:
            return 0

        # Fase 1: move para nomes temporarios para evitar conflito de nomes.
        temp_plan = []
        for idx, (lin, original_name, target_name) in enumerate(rename_plan, 1):
            temp_name = f"__ENGETAK_TMP_{lin}_{idx}__"
            try:
                self._doc.Sheets.Item(lin).Name = temp_name
                temp_plan.append((lin, original_name, target_name))
            except Exception as exc:
                self._log("WARN", f"Folha {original_name!r} nao pode ser renomeada: {exc}")

        # Fase 2: aplica os nomes finais; em falha, devolve o nome original.
        renamed = 0
        for lin, original_name, target_name in temp_plan:
            try:
                self._doc.Sheets.Item(lin).Name = target_name
                renamed += 1
            except Exception as exc:
                try:
                    self._doc.Sheets.Item(lin).Name = original_name
                except Exception:
                    pass
                self._log("WARN", f"Folha {original_name!r} manteve o nome original: {exc}")

        # Atualiza cache local com os nomes atuais das folhas.
        for sheet_info in self._sheets:
            try:
                sheet_info["name"] = str(self._doc.Sheets.Item(int(sheet_info["lin"])).Name)
            except Exception:
                continue

        return renamed

    def _get_active_sheet_index(self):
        if self._doc is None:
            return None

        try:
            active_sheet = self._doc.Sheets.ActiveSheet
        except Exception:
            active_sheet = None

        if active_sheet is not None:
            try:
                return int(active_sheet.Index)
            except Exception:
                pass

            try:
                active_name = str(active_sheet.Name)
            except Exception:
                active_name = ""

            if active_name:
                try:
                    total = int(self._doc.Sheets.Count)
                except Exception:
                    total = 0
                for idx in range(1, total + 1):
                    try:
                        if str(self._doc.Sheets.Item(idx).Name) == active_name:
                            return idx
                    except Exception:
                        continue

        if self._sheets:
            return int(self._sheets[0]["lin"])

        return None

    def _pull_from_3d(self):
        if self._is_busy:
            return
        if self._doc is None:
            messagebox.showerror("EngetakXBP", "Conecte primeiro em um .CATDrawing ativo.")
            return

        if not self._sheets:
            messagebox.showinfo("EngetakXBP", "Nenhuma folha valida para processar.")
            return

        # Projeto fixo: XBP
        global _RUNTIME_PROJECT_TYPE
        _RUNTIME_PROJECT_TYPE = "XBP"

        self._txt_log.config(state="normal")
        self._txt_log.delete("1.0", "end")
        self._txt_log.config(state="disabled")
        self._clear_run_state()
        self._reset_temp_debug_log()
        self._btn_copy_qa.grid_remove()

        try:
            self._begin_busy("Classificando e renomeando folhas...", determinate=False)
            self._set_status("Classificando e renomeando folhas no padrao FIAT...", ACCENT)
            self.update_idletasks()

            self._3d_params_cache = {}
            group_context = self._classify_all_sheets()
            rename_plan = _plan_fiat_renames(self._doc, self._sheets)
            name_problems = _sheets_with_name_problem(self._sheets, group_context)
            confirm_text = _pull_confirmation_text(rename_plan, skipped=name_problems, sheets=self._sheets)
            if not messagebox.askyesno("EngetakXBP", confirm_text, parent=self):
                self._end_busy()
                self._set_status("Puxar 3D cancelado. Nada foi alterado.", WARN)
                return
            renamed_count = self._rename_sheets_fiat(rename_plan)

            total = len(self._sheets)
            n_conj = sum(1 for s in self._sheets if str(s.get("type", "")).upper() == "CONJUNTO")
            n_peca = sum(1 for s in self._sheets if str(s.get("type", "")).upper() == "PECA")
            n_oxi = sum(1 for s in self._sheets if str(s.get("type", "")).upper() == "OXICORTE")

            self._log_section_start(f"PUXAR 3D \u2192 2D  \u00b7  {total} folha(s)")
            if renamed_count > 0:
                self._log("OK", f"Renomeacao FIAT aplicada em {renamed_count} folha(s).")
            else:
                self._log("OK", "Folhas ja estavam no padrao FIAT.")

            self._progress.stop()
            self._progress.configure(mode="determinate", maximum=max(1, total), value=0)

            processed = 0
            failed = 0
            skipped = 0
            group_label_cache: dict = {}
            try:
                for sheet_pos, sheet_info in enumerate(self._sheets, 1):
                    lin = sheet_info["lin"]
                    sname = sheet_info["name"]
                    self._step_busy(sheet_pos, f"Folha {sheet_pos}/{total}: {sname}")

                    # Nome 3D fora do padrao: so avisa e nao preenche a folha.
                    # Nao fecha nem altera nenhum arquivo no CATIA.
                    if int(lin) in name_problems:
                        skipped += 1
                        doc_name, reason = name_problems[int(lin)]
                        self._log_sheet_skipped(sname, doc_name, reason, sheet_pos=sheet_pos, total=total)
                        continue

                    self._sheet_log_buffer = []
                    try:
                        summary = self._process_sheet(lin, sname, sheet_pos, group_context, group_label_cache,
                                                   sheet_type=sheet_info.get("type", ""))

                        # Apos processar a folha de grupo, cacheia os campos de comp-label-ass
                        # para replicar nas folhas de peca
                        if not group_label_cache and summary.get("is_group_sheet"):
                            group_label_cache = _read_group_label_cache(
                                self._doc, lin, _cfg_write_view_order()
                            )

                        warns = [m for _, m in self._sheet_log_buffer]
                        warns = self._filter_expected_warnings(summary, warns)
                        warns = _collapse_repeated_warnings(warns)
                        self._log_sheet_result(sname, summary, warns, sheet_pos=sheet_pos, total=total)
                        processed += 1
                    except Exception as exc:
                        failed += 1
                        self._log_sheet_error(sname, str(exc))
                    finally:
                        self._sheet_log_buffer = None
            finally:
                self._end_busy()

            status = f"Concluido \u2014 {processed} folha(s) OK"
            if skipped:
                status += f" \u00b7 {skipped} nao preenchida(s) (nome)"
            if failed:
                status += f" \u00b7 {failed} com erro"
            tipo_str = f"Conjunto:{n_conj}  Peca:{n_peca}  Oxicorte:{n_oxi}"
            self._log_section_end(f"{status}  \u00b7  {tipo_str}", ok=(failed == 0 and skipped == 0))
            self._log("OK", f"Log temporario CG: {self._temp_debug_log_path}")
            self._set_status(status, WARN if (failed or skipped) else OK_CLR)
            if skipped:
                messagebox.showwarning(
                    "EngetakXBP",
                    f"{skipped} folha(s) nao foram preenchidas porque o 3D tem nome fora do padrao.\n\n"
                    + "\n".join(f"{n}: {r}" for n, r in name_problems.values())
                    + "\n\nNenhum arquivo foi fechado. Corrija o nome no CATIA e rode de novo.",
                    parent=self,
                )
        finally:
            _RUNTIME_PROJECT_TYPE = ""

    def _process_sheet(self, lin: int, sheet_name: str, sheet_pos: int = None,
                       group_context: dict = None, group_label_cache: dict = None,
                       sheet_type: str = "") -> dict:
        """Processa uma folha e retorna summary com detalhes de cada operacao."""
        if group_context is None:
            group_context = {}
        if group_label_cache is None:
            group_label_cache = {}
        
        # Ativa o documento antes de qualquer operacao para garantir contexto correto
        try:
            self._doc.Activate()
        except Exception:
            pass
        
        # ===== Determinar tipo de folha =====
        # Usa o tipo pre-classificado se disponivel; senao detecta na hora (fallback).
        # A classificacao e feita pelos componentes, sem depender de vista 3D.
        if sheet_type in _SHEET_TYPES:
            _sheet_type = sheet_type
        else:
            _sheet_type = _detect_sheet_type(self._doc, lin)
        if _sheet_type not in _SHEET_TYPES:
            raise RuntimeError(f"[{sheet_name}] Tipo de folha nao identificado; nenhum campo foi alterado.")

        root_obj, doc3d, without_3d_view = self._sheet_3d_source(lin, sheet_name, _sheet_type, group_context)

        try:
            sheet = self._doc.Sheets.Item(lin)
        except Exception as exc:
            raise RuntimeError(f"[{sheet_name}] Falha ao acessar folha: {exc}")

        # Ativa a folha antes de qualquer escrita — obrigatorio no CATIA Drawing
        # para que GetModifiableObject e Components funcionem corretamente via COM.
        try:
            sheet.Activate()
        except Exception:
            pass

        write_views = _cfg_write_view_order()
        total_sheets = len(self._sheets)
        display_lin = sheet_pos if sheet_pos is not None else lin
        _warned_absent = set()

        # Summary acumulado ao longo do processamento
        summary = {
            "doc3d_name": "",
            "plates": {},
            "roughness": None,
            "fix_mov": None,
            "fields_written": 0,
            "is_group_sheet": False,
            "sheet_type": sheet_type or "",
            "group_side_mode": "",
        }

        # ===== Nome do documento 3D =====
        try:
            doc_name = str(doc3d.Name) if doc3d is not None else ""
        except Exception:
            doc_name = ""
        summary["doc3d_name"] = os.path.splitext(doc_name)[0] if doc_name and not without_3d_view else ""
        summary["without_3d_view"] = without_3d_view
        if without_3d_view:
            self._log("INFO", "Folha de oxicorte sem vista 3D (desenho colado na Main View): "
                              "dados lidos do conjunto.")

        _is_conjunto  = (_sheet_type == "CONJUNTO")
        _is_peca      = (_sheet_type == "PECA")
        _is_oxicorte  = (_sheet_type == "OXICORTE")
        _is_group_sheet = _is_conjunto   # alias para compatibilidade
        summary["is_group_sheet"] = _is_conjunto
        summary["sheet_type"] = _sheet_type

        sheet_side_mode = next(
            (
                str(s.get("group_side_mode", ""))
                for s in self._sheets
                if int(s.get("lin", -1)) == int(lin)
            ),
            "",
        )
        if sheet_side_mode:
            summary["group_side_mode"] = sheet_side_mode

        expected_plate_d = None
        expected_plate_s = None
        if _is_group_sheet:
            parsed = _parse_doc_name(doc_name)
            if parsed is not None:
                sheet_side_mode = _group_side_mode(parsed) or sheet_side_mode
                summary["group_side_mode"] = sheet_side_mode

                expected_plate_d = sheet_side_mode in ("D/S", "D", "Z")
                expected_plate_s = sheet_side_mode in ("D/S", "S")

                if not expected_plate_d:
                    _delete_plate_instances(self._doc, lin, "comp-plate-d")
                if not expected_plate_s:
                    # Regra especial de exclusividade: nunca manter plaqueta do lado nao esperado.
                    # Isso cobre D-only, S-only e tambem Z-only.
                    _delete_plate_instances(self._doc, lin, "comp-plate-s")

                for should_have, comp_name, side_key, x, y in (
                    (expected_plate_d, "comp-plate-d", "d", 27, 15),
                    (expected_plate_s, "comp-plate-s", "s", 60, 15),
                ):
                    if should_have:
                        try:
                            _sync_visual_component(self._doc, lin, [comp_name], comp_name, (x, y))
                        except Exception as exc:
                            summary["plates"][side_key] = str(exc)
                            self._log("WARN", str(exc))
                            continue
                        existing = _find_instance_in_sheet(self._doc, lin, comp_name)
                        comp_cfg = next(
                            (c for c in _cfg_component_mappings() if c.get("component") == comp_name),
                            None,
                        )
                        if existing is not None:
                            # Ja existe — apenas atualiza os campos via instancia
                            summary["plates"][side_key] = "atualizada"
                            if comp_cfg:
                                for mapping in (comp_cfg.get("field_mappings") or []):
                                    prop_name = str(mapping.get("property", "")).strip()
                                    source = mapping.get("source") or {}
                                    try:
                                        val = self._resolve_mapping_value(
                                            root_obj, sheet, sheet_name, source,
                                            display_lin, total_sheets, doc3d, group_context,
                                        )
                                        if val:
                                            existing.GetModifiableObject(prop_name).Text = val
                                            summary["fields_written"] += 1
                                    except Exception:
                                        pass
                        else:
                            # Nao existe — insere e preenche via instancia
                            try:
                                instance = _insert_plate_component(self._doc, lin, comp_name, x, y)
                                summary["plates"][side_key] = "inserida"
                                if instance is not None and comp_cfg:
                                    for mapping in (comp_cfg.get("field_mappings") or []):
                                        prop_name = str(mapping.get("property", "")).strip()
                                        source = mapping.get("source") or {}
                                        try:
                                            val = self._resolve_mapping_value(
                                                root_obj, sheet, sheet_name, source,
                                                display_lin, total_sheets, doc3d, group_context,
                                            )
                                            if val:
                                                instance.GetModifiableObject(prop_name).Text = val
                                                summary["fields_written"] += 1
                                        except Exception:
                                            pass
                            except Exception as exc:
                                summary["plates"][side_key] = str(exc)
                    else:
                            summary["plates"][side_key] = "removida"

        if _is_peca:
            standard = load_company_standard()
            for family, parameter in (("roughness", "-RUGOSIDADE"), ("surface", "-TRAT. SUPERFICIAL")):
                raw = self._cached_param_get(root_obj, doc3d, parameter)
                try:
                    if raw is None:
                        raise RuntimeError(f"Parametro {parameter} ausente; simbolos existentes preservados.")
                    value = str(raw).strip()
                    if family == "roughness":
                        names = [entry["name"] for entry in standard["roughness_components"]]
                        expected = _get_roughness_component_for_value(value) if value else None
                    else:
                        names = list(standard["surface_treatments"])
                        expected = surface_component(value, standard) if value else None
                    if value and not expected:
                        raise RuntimeError(f"Valor {value!r} sem componente XBP; simbolos preservados.")
                    coordinates = _component_xy(family, sheet) if expected else None
                    status = _sync_visual_component(self._doc, lin, names, expected, coordinates)
                    summary[family] = {"status": status, "value": value, "component": expected or ""}
                    if family == "surface":
                        self._log("INFO", f"Tratamento superficial: {status} ({value or 'vazio'}).")
                except Exception as exc:
                    summary[family] = {"status": str(exc), "value": str(raw or ""), "component": ""}
                    self._log("WARN", str(exc))

        if _is_group_sheet:
            context_root = group_context.get("root_obj", root_obj)
            context_doc = group_context.get("doc3d", doc3d)
            raw = self._cached_param_get(context_root, context_doc, "-FIXO OU MOVEL")
            try:
                if raw is None:
                    raise RuntimeError("Parametro FIX/MOV ausente; simbolos preservados.")
                value = str(raw).strip().upper()
                if value not in ("", "FIX", "MOV"):
                    raise RuntimeError(f"FIX/MOV invalido: {value!r}; simbolos preservados.")
                expected = {"FIX": "comp-fix", "MOV": "comp-mov"}.get(value)
                coordinates = _get_fix_mov_xy(sheet) if expected else None
                status = _sync_visual_component(self._doc, lin, ["comp-fix", "comp-mov"], expected, coordinates)
                summary["fix_mov"] = {"status": status, "value": value, "component": expected or ""}
            except Exception as exc:
                summary["fix_mov"] = {"status": str(exc), "value": str(raw or ""), "component": ""}
                self._log("WARN", str(exc))

        # ===== Processar componentes regulares =====
        for comp_cfg in _cfg_component_mappings():
            component = str(comp_cfg.get("component", "")).strip()
            skip_if_not_found = bool(comp_cfg.get("skip_if_not_found", False))

            # Filtra por tipo de folha
            # (OXICORTE: so comp-label-ass e as legendas de corte)
            if not _component_applies_to_sheet(comp_cfg, _sheet_type):
                continue
            if skip_if_not_found and _find_instance_in_sheet(self._doc, lin, component, exact=True) is None:
                continue

            # Plaquetas de lado nao esperado foram removidas de proposito,
            # entao nao devem gerar tentativa de escrita nem aviso de ausencia.
            component_low = component.lower()

            if _is_group_sheet and component_low == "comp-plate-d" and expected_plate_d is False:
                continue
            if _is_group_sheet and component_low == "comp-plate-s" and expected_plate_s is False:
                continue

            for mapping in (comp_cfg.get("field_mappings") or []):
                prop_name = str(mapping.get("property", "")).strip()
                source = mapping.get("source") or {}

                # comp-label-ass em folha de peca: usa cache da folha de grupo
                # (exceto campos que dependem da folha/vista atual)
                _PER_SHEET = {"txt-sheet", "txt-total-sheet", "txt-scale"}
                if (not _is_group_sheet
                        and component == "comp-label-ass"
                        and group_label_cache
                        and prop_name not in _PER_SHEET
                        and prop_name in group_label_cache):
                    value = group_label_cache[prop_name]
                else:
                    try:
                        value = self._resolve_mapping_value(root_obj, sheet, sheet_name, source, display_lin, total_sheets, doc3d, group_context)
                    except Exception as exc:
                        self._log("WARN", f"{component}.{prop_name}: {exc}")
                        continue

                written = set_field_any_view(self._doc, lin, component, prop_name, value, preferred_views=write_views)
                if written:
                    summary["fields_written"] += 1
                elif skip_if_not_found:
                    if component not in _warned_absent:
                        self._log("WARN", f"Componente '{component}' ausente nesta folha.")
                        _warned_absent.add(component)
                else:
                    raise RuntimeError(f"[{sheet_name}] Falha ao escrever {prop_name} em {component}.")

            for mapping in (comp_cfg.get("justification_mappings") or []):
                prop_name = str(mapping.get("property", "")).strip()
                source = mapping.get("source") or {}
                try:
                    raw = self._resolve_mapping_value(root_obj, sheet, sheet_name, source, display_lin, total_sheets, doc3d, group_context)
                except Exception as exc:
                    self._log("WARN", f"{component}.{prop_name} [alinhamento]: {exc}")
                    continue
                if raw == "":
                    continue
                try:
                    just_int = int(raw)
                except ValueError:
                    continue
                written = set_justification_any_view(self._doc, lin, component, prop_name, just_int, preferred_views=write_views)
                if not written:
                    if skip_if_not_found:
                        if component not in _warned_absent:
                            self._log("WARN", f"Componente '{component}' ausente \u2014 alinhamento nao aplicado.")
                            _warned_absent.add(component)
                    else:
                        raise RuntimeError(f"[{sheet_name}] Falha ao aplicar justificativa em {component}.{prop_name}.")

        return summary

    def _resolve_mapping_value(
        self,
        root_obj,
        sheet,
        sheet_name: str,
        source: dict,
        sheet_lin: int = 1,
        total_sheets: int = 1,
        doc3d=None,
        group_context: dict = None,
    ) -> str:
        if group_context is None:
            group_context = {}
        source_type = str(source.get("type", "")).strip()

        if source.get("scope") == "group":
            if group_context:
                root_obj = group_context["root_obj"]
                doc3d = group_context.get("doc3d")
            elif doc3d is None or not str(doc3d.Name).lower().endswith(".catproduct"):
                raise RuntimeError(f"[{sheet_name}] Grupo 3D nao localizado.")

        if source_type in NAME_SOURCES:
            if source_type in GROUP_SOURCES:
                name = str(group_context.get("doc_name", ""))
                if not name and doc3d is not None and str(doc3d.Name).lower().endswith(".catproduct"):
                    name = str(doc3d.Name)
                if not name:
                    raise RuntimeError(f"[{sheet_name}] Grupo 3D nao localizado para o campo {source_type}.")
            else:
                name = str(doc3d.Name) if doc3d is not None else ""
            return resolve_name(source_type, parse_xbp_name(name), str(source.get("side", "d")), _SETTINGS, raw_name=name)

        if source_type == "literal":
            settings_key = source.get("settings_key", "")
            if settings_key:
                val = _get_setting(settings_key)
                if val:
                    return val
            return str(source.get("value", ""))

        if source_type == "param":
            param_name = str(source.get("param", "")).strip()
            val = self._cached_param_get(root_obj, doc3d, param_name)
            if val is None:
                raise RuntimeError(f"[{sheet_name}] Parametro {param_name} nao encontrado no 3D.")
            return str(val).strip()

        if source_type == "compose":
            params = source.get("params") or []
            separator = str(source.get("separator", " "))
            values = []
            for param_name in params:
                pname = str(param_name).strip()
                val = self._cached_param_get(root_obj, doc3d, pname)
                if val is None:
                    raise RuntimeError(f"[{sheet_name}] Parametro {pname} nao encontrado no 3D.")
                values.append(str(val).strip())
            if any(not item for item in values):
                self._log("WARN", f"Campo com dado incompleto no 3D: {', '.join(params)}.")
            return separator.join(values)

        if source_type == "date_now":
            # Data fixa definida no JSON de configuracao 2D
            # Se nao configurada, retorna vazio (nao preenche o campo)
            return _get_setting("date").strip()

        if source_type == "front_view_scale":
            try:
                return get_front_view_scale(sheet, _cfg_scale_view_name())
            except RuntimeError:
                is_oxycut = any(
                    str(s.get("name", "")) == str(sheet_name)
                    and str(s.get("type", "")).upper() == "OXICORTE"
                    for s in self._sheets
                )
                if not is_oxycut:
                    raise
                return get_main_view_scale(sheet)

        if source_type == "sheet_number":
            return str(sheet_lin)

        if source_type == "sheet_count_total":
            return str(total_sheets)

        if source_type == "param_skip_materials":
            param_name = str(source.get("param", "")).strip()
            material_param = str(source.get("material_param") or "-MATERIAL").strip()
            excluded = [str(k).upper() for k in (source.get("excluded_material_keywords") or [])]
            material_val = self._cached_param_get(root_obj, doc3d, material_param)
            if material_val is None and group_context:
                material_val = self._cached_param_get(group_context["root_obj"], group_context.get("doc3d"), material_param)
            material_up = str(material_val or "").upper()
            if any(kw in material_up for kw in excluded):
                return ""
            val = self._cached_param_get(root_obj, doc3d, param_name)
            if val is None and group_context:
                val = self._cached_param_get(group_context["root_obj"], group_context.get("doc3d"), param_name)
            if val is None:
                raise RuntimeError(f"[{sheet_name}] Parametro {param_name} nao encontrado no 3D.")
            return str(val).strip()

        if source_type in ("assembly_mass", "assembly_cg_x", "assembly_cg_y", "assembly_cg_z"):
            if not group_context and (doc3d is None or not str(doc3d.Name).lower().endswith(".catproduct")):
                raise RuntimeError(f"[{sheet_name}] Massa/CG exigem grupo 3D.")
            # Usa o root_obj do grupo quando disponivel.
            # CG deve vir de Center Of Gravity (Analyze.GetGravityCenter).
            target_obj = group_context["root_obj"] if group_context else root_obj

            mass_kg = None
            cog_mm = None
            inertia_mass_kg = None
            analyze_mass_kg = None
            analyze_cog_mm = None

            # Massa pode vir de Inertia quando disponivel.
            try:
                inertia = target_obj.GetTechnologicalObject("Inertia")
                if inertia is not None:
                    try:
                        inertia_mass_kg = float(inertia.Mass)
                        mass_kg = inertia_mass_kg
                    except Exception:
                        pass
            except Exception:
                pass

            # Center of Gravity: sempre por Analyze.GetGravityCenter
            # (o mesmo conceito exibido como Center Of Gravity no CATIA).
            # TODO: A feature de encontrar o centro de gravidade não está funcionando corretamente.
            # Revisar implementação do Analyze.GetGravityCenter() e validar resultados.
            try:
                analyze = target_obj.Analyze
            except Exception as exc:
                raise RuntimeError(f"[{sheet_name}] Analyze indisponivel no 3D: {exc}")

            if mass_kg is None:
                try:
                    analyze_mass_kg = float(analyze.Mass)
                    mass_kg = analyze_mass_kg
                except Exception as exc:
                    raise RuntimeError(f"[{sheet_name}] Falha ao ler massa: {exc}")
            else:
                try:
                    analyze_mass_kg = float(analyze.Mass)
                except Exception:
                    analyze_mass_kg = None

            try:
                cog = [0.0, 0.0, 0.0]
                analyze.GetGravityCenter(cog)
                # Usa exatamente o retorno de Analyze.GetGravityCenter(array),
                # conforme documentacao do CATIA para Center Of Gravity.
                analyze_cog_mm = {
                    "assembly_cg_x": float(cog[0]),
                    "assembly_cg_y": float(cog[1]),
                    "assembly_cg_z": float(cog[2]),
                }
                cog_mm = dict(analyze_cog_mm)
            except Exception as exc:
                raise RuntimeError(f"[{sheet_name}] Falha ao ler centro de gravidade: {exc}")

            is_group_sheet_for_debug = any(
                str(s.get("name", "")) == str(sheet_name)
                and str(s.get("type", "")).upper() == "CONJUNTO"
                for s in self._sheets
            )

            debug_key = str(sheet_name)
            if is_group_sheet_for_debug and debug_key not in self._temp_cg_debug_seen:
                self._temp_cg_debug_seen.add(debug_key)

                def _fmt_num(v):
                    return "n/a" if v is None else f"{float(v):.3f}"

                def _fmt_vec(vec):
                    if not vec:
                        return "(n/a, n/a, n/a)"
                    return (
                        f"({_fmt_num(vec.get('assembly_cg_x'))}, "
                        f"{_fmt_num(vec.get('assembly_cg_y'))}, "
                        f"{_fmt_num(vec.get('assembly_cg_z'))})"
                    )

                self._append_temp_debug_log(
                    f"[{sheet_name}] "
                    f"Inertia mass(kg)={_fmt_num(inertia_mass_kg)} "
                    f"Analyze mass(kg)={_fmt_num(analyze_mass_kg)} "
                    f"Analyze COG(mm)={_fmt_vec(analyze_cog_mm)} | "
                    f"Final mass(kg)={_fmt_num(mass_kg)} "
                    f"Final COG(mm)={_fmt_vec(cog_mm)}"
                )

            if source_type == "assembly_mass":
                return f"{mass_kg:.3f}".replace(".", ",") + "kg"

            val = float(cog_mm[source_type])
            if abs(val) < 0.0005:
                val = 0.0
            return f"{val:.3f}".replace(".", ",") + "mm"

        if source_type == "fix_mov_justification":
            # Substituido por insercao de comp-fix / comp-mov; mantido para compatibilidade.
            return ""

        raise RuntimeError(f"[{sheet_name}] source.type invalido: {source_type}")
