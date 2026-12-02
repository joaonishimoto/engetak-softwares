import os
import sys
import logging
import tkinter as tk
from version import APP_VERSION
from tkinter import messagebox, ttk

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

from colors import ACCENT, ALT, BG, BTN_NEG, CHANGED, CHG_FG, ERR, FG, MUTED, OK_CLR, ROW, TIP_BG, WARN
import licensing
from profile_runtime import ProfileError, get_parameter_3d_config, get_profile_info
from standard_loader import load_company_standard, surface_label, welded_surface
from catia_errors import _get_catia_safe, _get_active_document, _validate_document_type, CATIAError
from xbp_naming import parse_xbp_name

_LOGGER = logging.getLogger("engetakxbp.parametros3d")

ROW_H = 30
HDR_H = 32
GRID_GAP = 4
APP_PAD = 14
SECTION_GAP = 10
FOOTER_BG = "#1E2020"


class _ToolTip:
    def __init__(self, widget, text: str):
        self._widget = widget
        self._text = str(text or "").strip()
        self._tip = None
        if not self._text:
            return
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)
        widget.bind("<Destroy>", self._hide)

    def _show(self, event=None):
        if self._tip is not None:
            return
        self._tip = tk.Toplevel(self._widget)
        self._tip.wm_overrideredirect(True)
        x = (event.x_root + 12) if event is not None else self._widget.winfo_rootx() + 12
        y = (event.y_root + 12) if event is not None else self._widget.winfo_rooty() + 12
        self._tip.wm_geometry(f"+{x}+{y}")
        tk.Label(
            self._tip,
            text=self._text,
            bg=TIP_BG,
            fg=FG,
            relief="flat",
            font=("Segoe UI", 8),
            padx=8,
            pady=5,
            justify="left",
            wraplength=320,
        ).pack()

    def _hide(self, _event=None):
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None


def _match_opt(options, value: str):
    if not value:
        return "", True
    normalized = " ".join(str(value).split()).casefold()
    for option in options:
        if " ".join(str(option).split()).casefold() == normalized:
            return option, True
    return value, False


def _unique_preserve(values):
    seen = set()
    ordered = []
    for value in values:
        text = str(value).strip()
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        ordered.append(text)
    return ordered


def _parse_roughness_value(value: str):
    text = " ".join(str(value or "").replace("\n", " ").split())
    if not text:
        return "", []

    if "(" not in text or ")" not in text:
        tokens = _unique_preserve(text.split())
        if not tokens:
            return "", []
        return tokens[0], tokens

    open_idx = text.find("(")
    close_idx = text.find(")", open_idx + 1)
    if close_idx < 0:
        close_idx = len(text)

    base = " ".join(text[:open_idx].split()).strip()
    extras_text = " ".join(text[open_idx + 1:close_idx].split())
    extras = extras_text.split() if extras_text else []

    selected = _unique_preserve(([base] if base else []) + extras)
    if not selected:
        tokens = _unique_preserve(text.replace("(", " ").replace(")", " ").split())
        return (tokens[0], tokens) if tokens else ("", [])
    return base if base else selected[0], selected


def _format_roughness_value(base: str, selected):
    chosen = _unique_preserve(selected)
    if not chosen:
        return ""

    canonical_base = str(base or "").strip()
    chosen_keys = {item.casefold() for item in chosen}
    if not canonical_base or canonical_base.casefold() not in chosen_keys:
        canonical_base = chosen[0]

    extras = [item for item in chosen if item.casefold() != canonical_base.casefold()]
    if not extras:
        return canonical_base
    return f"{canonical_base} ({' '.join(extras)})"


def derive_prefix(doc_name: str) -> str:
    """OS do nome XBP (parte antes de _M-). Para outros nomes, o trecho antes do primeiro '-'."""
    parsed = parse_xbp_name(doc_name)
    if parsed is not None:
        return parsed["prefix"]
    base = doc_name.rsplit(".", 1)[0]
    if "_M-" in base:
        return base.split("_M-", 1)[0]
    dash = base.find("-")
    return base[:dash] if dash > 0 else base


def _param_targets(obj):
    yield obj
    try:
        yield obj.ReferenceProduct
    except Exception:
        pass


def catia_get(obj, param: str):
    found_empty = False
    for target in _param_targets(obj):
        try:
            value = target.Parameters.Item(param).Value
            if value is not None:
                return str(value)
            found_empty = True
        except Exception:
            pass
        try:
            value = target.UserRefProperties.Item(param).Value
            if value is not None:
                return str(value)
            found_empty = True
        except Exception:
            pass
    return "" if found_empty else None


def catia_exists(obj, param: str) -> bool:
    return catia_get(obj, param) is not None


def catia_set(obj, param: str, value: str):
    for target in _param_targets(obj):
        try:
            target.Parameters.Item(param).Value = value
            return
        except Exception:
            pass
        try:
            target.UserRefProperties.Item(param).Value = value
            return
        except Exception:
            pass
    raise RuntimeError(f"Parametro '{param}' nao encontrado para escrita.")


def catia_set_or_create(obj, param: str, value: str):
    try:
        catia_set(obj, param, value)
        return
    except Exception:
        pass

    for target in _param_targets(obj):
        try:
            target.UserRefProperties.CreateString(param, str(value))
        except Exception:
            pass
        try:
            target.UserRefProperties.Item(param).Value = value
            return
        except Exception:
            pass
        try:
            target.Parameters.Item(param).Value = value
            return
        except Exception:
            pass

    raise RuntimeError(f"Parametro '{param}' nao encontrado para escrita/criacao.")


def create_missing_user_parameters(part, param_names):
    """Cria parametros de texto ausentes direto na referencia da peca.

    Nao abre janelas, nao salva e nao fecha documentos: so altera a sessao do CATIA.
    Retorna a lista de parametros criados.
    """
    try:
        reference = part.ReferenceProduct
    except Exception:
        reference = part
    created = []
    for param in param_names:
        if catia_exists(part, param):
            continue
        reference.UserRefProperties.CreateString(param, "")
        created.append(param)
    if not created:
        return created
    still_missing = [param for param in created if not catia_exists(part, param)]
    if still_missing:
        raise RuntimeError("Parametros nao criados: " + ", ".join(still_missing))
    return created


class Engetak3DParametersApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title(f"EngetakXBP {APP_VERSION} - Parametros 3D")
        self.configure(bg=BG)
        self.geometry("1320x720")
        self.minsize(980, 580)

        self._catia = None
        self._doc = None
        self._parts = []
        self._group_info = {}
        self._standard = {}
        self._records = []
        self._cfg = {}
        self._profile_error = ""
        self._widgets = {}
        self._original = {}
        self._cb_opts = {}
        self._group_labels = {}
        self._license_payload = None
        self._license_days = 0
        self._action_buttons = []
        self._is_busy = False
        self._group_name_var = tk.StringVar(value="")
        self._group_type_pt_var = tk.StringVar(value="")
        self._group_type_en_var = tk.StringVar(value="")
        self._group_type_it_var = tk.StringVar(value="")
        self._group_fix_mov_var = tk.StringVar(value="")
        self._group_fix_mov_combo = None
        self._group_param_original = {}
        self._group_param_names = {
            "group_name": "-NOME DO GRUPO",
            "type_pt": "-TIPO PORTUGUES",
            "type_en": "-TIPO INGLES",
            "type_it": "-TIPO ITALIANO",
            "fix_mov": "-FIXO OU MOVEL",
        }

        self._param_names = []
        self._param_headers = []
        self._param_widths = []
        self._param_ctypes = []
        self._columns_by_param = {}
        self._autofill_rules = []
        self._roughness_components = []
        self._group_types = []
        self._automatic_surfaces = {}
        self._autofill_only_params = set()
        self._material_restrictions = []
        self._material_defaults = []
        self._wants_back = False
        self._default_roughness = ["0", "6.3", "3.2", "1.6", "0.8"]

        self._group_type_pt_var.trace_add("write", self._on_group_type_pt_changed)
        self._group_fix_mov_var.trace_add("write", self._on_group_fix_mov_changed)

        self._apply_styles()
        self._build_shell()
        self._load_configuration()
        self._connect()

        # Atalhos de produtividade (mantem fluxo de operacao sem mouse).
        self.bind("<F5>", lambda _e: self._connect())
        self.bind("<Control-r>", lambda _e: self._pull_parts())
        self.bind("<Control-s>", lambda _e: self._apply_changes())

    def _go_back(self):
        self._wants_back = True
        self.destroy()

    def _on_group_type_pt_changed(self, *_):
        pt = self._group_type_pt_var.get()
        group = next((group for group in self._group_types if str(group.get("pt", "")) == pt), None)
        if group is not None:
            self._group_type_en_var.set(str(group.get("en", "")))
            self._group_type_it_var.set(str(group.get("it", "")))

    def _on_group_fix_mov_changed(self, *_):
        for row in range(len(self._parts)):
            self._apply_welded_default(row)

    def _apply_material_rules(self, row):
        for column, parameter in enumerate(self._param_names):
            if self._is_blocked_by_material(row, column):
                widget = self._widgets.get((row, column))
                if widget is not None and widget.get() != "AUSENTE":
                    self._set_cell_value_from_autofill(row, column, "", ROW if row % 2 == 0 else ALT)

    def _apply_welded_default(self, row):
        if "-DESCRICAO PORTUGUES" not in self._param_names or "-TRAT. SUPERFICIAL" not in self._param_names:
            return
        description = self._widgets.get((row, self._param_names.index("-DESCRICAO PORTUGUES")))
        column = self._param_names.index("-TRAT. SUPERFICIAL")
        widget = self._widgets.get((row, column))
        if description is None or widget is None or description.get().strip().upper() != "SOLDADO":
            return
        if self._is_blocked_by_material(row, column):
            return
        current = widget.get().strip()
        if current == "AUSENTE":
            return
        value = welded_surface(current, self._group_fix_mov_var.get(), self._automatic_surfaces.get(row))
        if value != current:
            self._set_cell_value_from_autofill(row, column, value, ROW if row % 2 == 0 else ALT)
            self._automatic_surfaces[row] = value

    def set_license(self, payload, days_left):
        self._license_payload = payload
        self._license_days = days_left
        text, color = licensing.format_status(payload, days_left)
        self._lbl_license.config(text=text, fg=color)

    def _apply_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Dark.TCombobox", fieldbackground=ROW, background=BTN_NEG, foreground=FG, borderwidth=0)
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", ROW)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", ROW)],
            selectforeground=[("readonly", FG)],
        )
        style.configure("Changed.TCombobox", fieldbackground=CHANGED, background=BTN_NEG, foreground=CHG_FG, borderwidth=0)
        style.map(
            "Changed.TCombobox",
            fieldbackground=[("readonly", CHANGED)],
            foreground=[("readonly", CHG_FG)],
            selectbackground=[("readonly", CHANGED)],
            selectforeground=[("readonly", CHG_FG)],
        )
        style.configure("Error.TCombobox", fieldbackground=ERR, background=BTN_NEG, foreground=FG, borderwidth=0)
        style.map(
            "Error.TCombobox",
            fieldbackground=[("readonly", ERR)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", ERR)],
            selectforeground=[("readonly", FG)],
        )
        style.configure("Dark.Vertical.TScrollbar", background=BTN_NEG, troughcolor=BG, borderwidth=0)
        style.configure("Dark.Horizontal.TScrollbar", background=BTN_NEG, troughcolor=BG, borderwidth=0)
        style.configure("Accent.Horizontal.TProgressbar", troughcolor=ROW, bordercolor=ROW, background=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT)

    def _build_shell(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        root = tk.Frame(self, bg=BG)
        root.grid(row=0, column=0, sticky="nsew")
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(5, weight=1)
        root.grid_rowconfigure(6, minsize=1)

        header = tk.Frame(root, bg=BG)
        header.grid(row=0, column=0, sticky="ew", padx=APP_PAD, pady=(APP_PAD, 6))
        header.grid_columnconfigure(0, weight=1)

        tk.Label(
            header,
            text="ENGETAK NEXT - PARAMETROS 3D",
            bg=BG,
            fg=ACCENT,
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self._lbl_license = tk.Label(
            header,
            text="Licenca: ...",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="e",
        )
        self._lbl_license.grid(row=0, column=1, sticky="e")

        status_row = tk.Frame(root, bg=BG)
        status_row.grid(row=1, column=0, sticky="ew", padx=APP_PAD, pady=(0, 8))
        status_row.grid_columnconfigure(0, weight=1)

        self._lbl_status = tk.Label(
            status_row,
            text="Aguardando configuracao...",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self._lbl_status.grid(row=0, column=0, sticky="w")

        self._lbl_busy = tk.Label(
            status_row,
            text="",
            bg=BG,
            fg=ACCENT,
            font=("Segoe UI", 9, "bold"),
            anchor="e",
        )
        self._lbl_busy.grid(row=0, column=1, sticky="e", padx=(12, 0))

        self._progress = ttk.Progressbar(
            status_row,
            style="Accent.Horizontal.TProgressbar",
            orient="horizontal",
            mode="indeterminate",
            length=220,
        )
        self._progress.grid(row=0, column=2, sticky="e", padx=(10, 0))
        self._progress.grid_remove()

        actions = tk.Frame(root, bg=BG)
        actions.grid(row=2, column=0, sticky="ew", padx=APP_PAD, pady=(0, SECTION_GAP))
        actions.grid_columnconfigure(0, weight=1)

        left_actions = tk.Frame(actions, bg=BG)
        left_actions.grid(row=0, column=0, sticky="w")

        right_actions = tk.Frame(actions, bg=BG)
        right_actions.grid(row=0, column=1, sticky="e")

        btn_back = self._button(left_actions, "\u2190 Voltar", self._go_back)
        btn_back.grid(row=0, column=0, padx=(0, 12))
        btn_back.configure(fg=MUTED)
        btn_back.bind("<Enter>", lambda _e: btn_back.config(bg="#5A5A5A", fg=FG))
        btn_back.bind("<Leave>", lambda _e: btn_back.config(bg=BTN_NEG, fg=MUTED))

        btn_reload = self._button(left_actions, "Recarregar grupo", self._connect)
        btn_reload.grid(row=0, column=1, padx=(0, 8))
        _ToolTip(btn_reload, "Reconecta ao CATIA, recarrega o grupo ativo e atualiza tabela e cabecalho.")

        btn_pull = self._button(left_actions, "Puxar pecas", self._pull_parts)
        btn_pull.grid(row=0, column=2, padx=(0, 8))
        _ToolTip(btn_pull, "Atualiza a lista de pecas do primeiro nivel do grupo ativo (exclui _COM, _FIX e _MOV).")

        btn_create = self._button(left_actions, "Criar parametros", self._create_missing_parameters)
        btn_create.grid(row=0, column=3)
        _ToolTip(btn_create, "Cria parametros ausentes nas pecas selecionadas pelo grupo e salva no CATIA.")

        btn_apply = self._button(right_actions, "Aplicar parametros", self._apply_changes, accent=True)
        btn_apply.grid(row=0, column=0)
        _ToolTip(btn_apply, "Grava no CATIA todas as alteracoes pendentes da tabela.")

        self._action_buttons = [btn_reload, btn_pull, btn_create, btn_apply]

        tk.Frame(root, bg=ACCENT, height=2).grid(row=3, column=0, sticky="ew", padx=APP_PAD, pady=(0, SECTION_GAP))

        self._group_frame = tk.Frame(root, bg=BG)
        self._group_frame.grid(row=4, column=0, sticky="ew", padx=APP_PAD, pady=(0, SECTION_GAP))

        self._grid_host = tk.Frame(root, bg=BG)
        self._grid_host.grid(row=5, column=0, sticky="nsew", padx=APP_PAD, pady=(0, SECTION_GAP))
        self._grid_host.grid_columnconfigure(0, weight=1)
        self._grid_host.grid_rowconfigure(0, weight=1)

        tk.Frame(root, bg=ACCENT, height=1).grid(row=6, column=0, sticky="ew", padx=APP_PAD)

        footer = tk.Frame(root, bg=FOOTER_BG)
        footer.grid(row=7, column=0, sticky="ew", padx=APP_PAD, pady=(0, APP_PAD))
        footer.grid_columnconfigure(1, weight=1)

        tk.Label(
            footer,
            text="Legenda: AUSENTE=nao existe | Lavanda=alterado | Vermelho=valor invalido",
            bg=FOOTER_BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(10, 8), pady=7)

        self._lbl_summary = tk.Label(
            footer,
            text="Atalhos: F5 recarrega | Ctrl+R puxa pecas | Ctrl+S aplica",
            bg=FOOTER_BG,
            fg=FG,
            font=("Segoe UI", 9, "bold"),
            anchor="e",
        )
        self._lbl_summary.grid(row=0, column=1, sticky="e", padx=(8, 10), pady=7)

    def _button(self, parent, text, command, accent=False):
        bg = ACCENT if accent else BTN_NEG
        fg = BG if accent else FG
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=7,
            cursor="hand2",
            bd=0,
            activebackground=BTN_NEG if accent else ACCENT,
            activeforeground=FG if accent else BG,
            takefocus=0,
        )

        def _on_enter(_event=None):
            if str(button.cget("state")) == "disabled":
                return
            button.configure(bg="#5A5A5A" if not accent else "#5cc9c1")

        def _on_leave(_event=None):
            button.configure(bg=bg)

        button.bind("<Enter>", _on_enter)
        button.bind("<Leave>", _on_leave)
        return button

    def _set_actions_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        for button in self._action_buttons:
            try:
                button.configure(state=state)
            except Exception:
                pass

    def _begin_busy(self, text: str, determinate=False, maximum=100):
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

    def _step_busy(self, value=None, text=None):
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

    def _clear_grid_host(self):
        for child in self._grid_host.winfo_children():
            child.destroy()

    def _load_configuration(self):
        try:
            self._cfg = get_parameter_3d_config()
            self._profile_error = ""
        except ProfileError as exc:
            self._cfg = {}
            self._profile_error = str(exc)

        try:
            self._standard = load_company_standard()
            self._records = list(self._standard.get("records", []))
        except FileNotFoundError:
            self._standard = {}
            self._records = []
            if not self._profile_error:
                self._profile_error = (
                    "Arquivo de padrao corporativo (parameters_3d.json) nao encontrado.\n"
                    "Verifique se a pasta 'company_standard' esta presente."
                )
        except ValueError as exc:
            self._standard = {}
            self._records = []
            if not self._profile_error:
                self._profile_error = str(exc)
        except Exception as exc:
            self._standard = {}
            self._records = []
            if not self._profile_error:
                self._profile_error = f"Falha ao carregar padrao corporativo: {exc}"

        columns = list(self._cfg.get("columns", []))
        # Regras de UI: SYM e FIX/MOV nao ficam mais por peça na tabela.
        filtered = []
        for col in columns:
            param_name = str(col.get("param_name", ""))
            if param_name in ("-SYM", "-FIXO OU MOVEL"):
                continue
            if param_name == "PECA":
                col = dict(col)
                col["width"] = max(320, int(col.get("width", 220)))
            filtered.append(col)
        columns = filtered
        self._param_names = [str(col.get("param_name", "")) for col in columns]
        self._param_headers = [str(col.get("header", col.get("param_name", ""))) for col in columns]
        self._param_widths = [int(col.get("width", 120)) for col in columns]
        self._param_ctypes = [int(col.get("ctype", 1)) for col in columns]
        self._columns_by_param = {str(col.get("param_name", "")): col for col in columns}
        self._autofill_rules = list(self._cfg.get("autofill_rules", []))
        self._roughness_components = list(self._standard.get("roughness_components", []))
        self._group_types = list(self._standard.get("group_types", []))
        self._autofill_only_params = {
            str(col.get("param_name", ""))
            for col in self._cfg.get("columns", [])
            if col.get("autofill_only")
        }
        self._material_restrictions = list(self._cfg.get("material_restrictions", []))
        self._material_defaults = list(self._cfg.get("material_defaults", []))

    def _connect(self):
        if self._is_busy:
            return
        self._begin_busy("Conectando ao CATIA...")
        self._load_configuration()
        try:
            if self._profile_error:
                self._show_error(f"Configuracao bloqueada.\n\n{self._profile_error}")
                return

            self._catia = _get_catia_safe()
            doc = _get_active_document(self._catia)
            _validate_document_type(doc, {".catproduct"})
            self._doc = doc

            self._refresh_view()
            self._set_status(f"Grupo carregado com {len(self._parts)} peca(s).", OK_CLR if self._parts else WARN)
        except CATIAError as exc:
            self._show_error(str(exc))
        except ValueError as exc:
            self._show_error(str(exc))
        finally:
            self._end_busy()

    def _virtual_assembly_suffixes(self):
        rules = dict(self._cfg.get("document_rules", {}))
        cfg_values = rules.get("virtual_assemblies_suffixes")
        if cfg_values is None:
            cfg_values = rules.get("excluded_suffixes")

        suffixes = cfg_values if isinstance(cfg_values, list) else ["_COM", "_FIX"]
        cleaned = []
        for value in suffixes:
            text = str(value).strip().upper()
            if not text:
                continue
            cleaned.append(text if text.startswith("_") else f"_{text}")
        return cleaned or ["_COM", "_FIX"]

    def _is_virtual_container(self, item, part_number: str):
        suffixes = self._virtual_assembly_suffixes()
        item_name = str(getattr(item, "Name", "")).strip()

        candidates = [part_number, item_name]
        for candidate in candidates:
            upper = str(candidate).strip().upper()
            if not upper:
                continue
            if "." in upper:
                upper = upper.rsplit(".", 1)[0]
            if any(upper.endswith(suffix) for suffix in suffixes):
                return True
        return False

    def _collect_parts(self):
        self._parts = []
        self._group_info = {}
        if not self._doc:
            return

        seen = set()
        try:
            root = self._doc.Product
            products = root.Products
            count = int(products.Count)
        except Exception:
            return

        excluded_virtual = 0
        for index in range(1, count + 1):
            try:
                item = products.Item(index)
                part_number = str(getattr(item, "PartNumber", "")).strip() or str(getattr(item, "Name", "")).strip()
                if self._is_virtual_container(item, part_number):
                    excluded_virtual += 1
                    continue
                if not part_number or part_number in seen:
                    continue
                seen.add(part_number)
                self._parts.append((part_number, item))
            except Exception:
                continue

        try:
            root_part_number = str(getattr(self._doc.Product, "PartNumber", "")).strip()
        except Exception:
            root_part_number = ""

        self._group_info = {
            "document_name": str(getattr(self._doc, "Name", "")),
            "part_number": root_part_number,
            "item_count": str(len(self._parts)),
            "prefix": derive_prefix(str(getattr(self._doc, "Name", ""))),
            "excluded_virtual": str(excluded_virtual),
        }

    def _refresh_view(self):
        self._automatic_surfaces.clear()
        self._widgets.clear()
        self._collect_parts()
        self._build_group_header()
        self._build_grid()
        for row in range(len(self._parts)):
            self._apply_material_rules(row)
        self._sync_group_fix_mov_from_parts()
        self._on_group_fix_mov_changed()
        self._update_summary()

    def _read_group_param(self, param_name: str):
        if not self._doc:
            return ""
        try:
            value = catia_get(self._doc.Product, param_name)
            return str(value or "").strip()
        except Exception:
            return ""

    def _load_group_params_into_form(self):
        raw_group_name = self._read_group_param(self._group_param_names["group_name"])
        raw_type_pt = self._read_group_param(self._group_param_names["type_pt"])
        raw_type_en = self._read_group_param(self._group_param_names["type_en"])
        raw_type_it = self._read_group_param(self._group_param_names["type_it"])
        raw_fix_mov = self._read_group_param(self._group_param_names["fix_mov"]).upper()

        if not raw_group_name:
            raw_group_name = str(self._group_info.get("part_number") or self._group_info.get("document_name") or "").strip()

        self._group_name_var.set(raw_group_name)
        self._group_type_pt_var.set(raw_type_pt)
        self._group_type_en_var.set(raw_type_en)
        self._group_type_it_var.set(raw_type_it or self._group_type_it_var.get())
        self._group_fix_mov_var.set(raw_fix_mov if raw_fix_mov in ("FIX", "MOV") else "")

        self._group_param_original = {
            self._group_param_names["group_name"]: raw_group_name,
            self._group_param_names["type_pt"]: raw_type_pt,
            self._group_param_names["type_en"]: raw_type_en,
            self._group_param_names["type_it"]: raw_type_it,
            self._group_param_names["fix_mov"]: self._group_fix_mov_var.get(),
        }

    def _sync_group_fix_mov_from_parts(self):
        current_group = str(self._group_fix_mov_var.get() or "").strip().upper()
        if current_group in ("FIX", "MOV"):
            if self._group_fix_mov_combo is not None:
                self._group_fix_mov_combo.configure(state="readonly")
            return

        if not self._parts:
            if self._group_fix_mov_combo is not None:
                self._group_fix_mov_combo.configure(state="readonly")
            self._group_fix_mov_var.set("")
            return

        values = []
        for _name, part in self._parts:
            current = catia_get(part, "-FIXO OU MOVEL")
            norm = str(current or "").strip().upper()
            if norm in ("FIX", "MOV"):
                values.append(norm)

        if self._group_fix_mov_combo is not None:
            self._group_fix_mov_combo.configure(state="readonly")

        if not values:
            self._group_fix_mov_var.set("")
            return

        first = values[0]
        is_same = all(v == first for v in values)
        self._group_fix_mov_var.set(first if is_same else "")

    def _update_summary(self):
        total = len(self._parts)
        ignored = self._group_info.get("excluded_virtual", "0")
        self._lbl_summary.configure(
            text=f"Pecas visiveis: {total} | Ignorados (_COM/_FIX/_MOV): {ignored} | Atalhos: F5/Ctrl+R/Ctrl+S"
        )

    def _build_group_header(self):
        for child in self._group_frame.winfo_children():
            child.destroy()
        self._group_labels.clear()

        profile_info = {}
        try:
            profile_info = get_profile_info()
        except Exception:
            profile_info = {}

        header_fields = list(self._cfg.get("group_header", []))
        if not header_fields:
            header_fields = [
                {"key": "document_name", "label": "GRUPO"},
                {"key": "part_number", "label": "PART NUMBER"},
                {"key": "item_count", "label": "PECAS"},
                {"key": "prefix", "label": "PREFIXO"},
            ]

        for col_idx in range(len(header_fields)):
            self._group_frame.grid_columnconfigure(col_idx, weight=1)
        for idx, field in enumerate(header_fields):
            card = tk.Frame(self._group_frame, bg=ROW, padx=12, pady=10)
            card.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else 8, 0), pady=(0, 4))
            label = str(field.get("label", field.get("key", "")))
            key = str(field.get("key", ""))
            value = self._group_info.get(key, "-")
            tk.Label(card, text=label, bg=ROW, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
            val_lbl = tk.Label(card, text=value, bg=ROW, fg=FG, font=("Segoe UI", 10, "bold"))
            val_lbl.pack(anchor="w", pady=(4, 0))
            self._group_labels[key] = val_lbl

        excluded = self._group_info.get("excluded_virtual", "0")
        tk.Label(
            self._group_frame,
            text=f"Itens ignorados por regra (_COM/_FIX/_MOV): {excluded}",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
        ).grid(row=1, column=0, columnspan=max(1, len(header_fields)), sticky="w", pady=(4, 0))

        if profile_info:
            info = tk.Label(self._group_frame, text=f"Perfil: {profile_info.get('profile_id', '')} | Projeto: {profile_info.get('project', '')}", bg=BG, fg=MUTED, font=("Segoe UI", 9))
            info.grid(row=2, column=0, columnspan=max(1, len(header_fields)), sticky="w", pady=(3, 0))

        self._load_group_params_into_form()

        form_row = 3 if profile_info else 2
        tk.Frame(self._group_frame, bg=ACCENT, height=1).grid(
            row=form_row,
            column=0,
            columnspan=max(1, len(header_fields)),
            sticky="ew",
            pady=(8, 8),
        )

        form = tk.Frame(self._group_frame, bg=ROW, padx=12, pady=10)
        form.grid(row=form_row + 1, column=0, columnspan=max(1, len(header_fields)), sticky="ew")
        for idx in range(5):
            form.grid_columnconfigure(idx, weight=1)

        tk.Label(form, text="NOME DO GRUPO", bg=ROW, fg=MUTED, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(form, text="TIPO PORTUGUES", bg=ROW, fg=MUTED, font=("Segoe UI", 8, "bold")).grid(row=0, column=1, sticky="w", padx=(10, 0))
        tk.Label(form, text="TIPO INGLES", bg=ROW, fg=MUTED, font=("Segoe UI", 8, "bold")).grid(row=0, column=2, sticky="w", padx=(10, 0))
        tk.Label(form, text="TIPO ITALIANO", bg=ROW, fg=MUTED, font=("Segoe UI", 8, "bold")).grid(row=0, column=3, sticky="w", padx=(10, 0))
        tk.Label(form, text="FIXO/MOVEL", bg=ROW, fg=MUTED, font=("Segoe UI", 8, "bold")).grid(row=0, column=4, sticky="w", padx=(10, 0))

        tk.Entry(form, textvariable=self._group_name_var, bg=ALT, fg=FG, insertbackground=FG, font=("Segoe UI", 9), relief="flat").grid(row=1, column=0, sticky="ew", pady=(5, 0), ipady=3)
        _pt_options = [str(g.get("pt", "")) for g in self._group_types if str(g.get("pt", "")).strip()]
        ttk.Combobox(
            form,
            textvariable=self._group_type_pt_var,
            values=_pt_options,
            style="Dark.TCombobox",
            state="readonly",
            font=("Segoe UI", 9),
        ).grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(5, 0), ipady=2)
        tk.Entry(
            form,
            textvariable=self._group_type_en_var,
            bg=ALT,
            fg=MUTED,
            font=("Segoe UI", 9),
            relief="flat",
            state="disabled",
            disabledbackground=ALT,
            disabledforeground=MUTED,
        ).grid(row=1, column=2, sticky="ew", padx=(10, 0), pady=(5, 0), ipady=3)

        self._group_fix_mov_combo = ttk.Combobox(
            form,
            textvariable=self._group_fix_mov_var,
            values=("", "FIX", "MOV"),
            style="Dark.TCombobox",
            state="readonly",
            width=14,
            font=("Segoe UI", 9),
        )
        self._group_fix_mov_combo.grid(row=1, column=4, sticky="ew", padx=(10, 0), pady=(5, 0), ipady=2)
        tk.Entry(form, textvariable=self._group_type_it_var, state="readonly", readonlybackground=ALT,
                 fg=MUTED, relief="flat", font=("Segoe UI", 9)).grid(
            row=1, column=3, sticky="ew", padx=(10, 0), pady=(5, 0), ipady=3)

        _ToolTip(self._group_fix_mov_combo, "Valor obrigatorio do grupo. Ao aplicar, grava no grupo e replica nas pecas visiveis.")

    def _combo_options_for_col(self, ci: int):
        param = self._param_names[ci]
        column = self._columns_by_param.get(param, {})
        if column.get("option_source") == "database":
            field = column.get("database_field") or self._cfg.get("database_key_field")
            return [str(record.get(field, "")) for record in self._records if str(record.get(field, "")).strip()]
        return [str(value) for value in column.get("options", [])]

    def _material_for_row(self, ri: int) -> str:
        mat_param = "-MATERIAL"
        if mat_param not in self._param_names:
            return ""
        ci = self._param_names.index(mat_param)
        w = self._widgets.get((ri, ci))
        return str(w.get() if w is not None else "").strip()

    def _is_blocked_by_material(self, ri: int, ci: int) -> bool:
        if ci < 0 or ci >= len(self._param_names):
            return False
        param = self._param_names[ci]
        mat = self._material_for_row(ri).upper()
        for rule in self._material_restrictions:
            if param not in rule.get("block_params", []):
                continue
            if mat in {str(m).upper() for m in rule.get("materials", [])}:
                return True
        return False

    def _warn_blocked_by_material(self, ri: int):
        mat = self._material_for_row(ri)
        messagebox.showwarning(
            "EngetakXBP - Regra de negocio",
            f"Tratamento nao permitido para o material:\n{mat}",
        )

    def _roughness_comp_to_display(self, raw: str) -> str:
        """Converte valor de rugosidade para display. Se for nome de comp legado, converte para 'final'."""
        text = str(raw or "").strip()
        if not text:
            return ""
        # Se for nome de componente legado (comp-roughness-N), converte para 'final'
        for c in self._roughness_components:
            if str(c.get("name", "")) == text:
                return str(c.get("final", "")) or text
        return text  # ja e valor 'final' ou desconhecido

    def _is_roughness_col(self, ci: int):
        if ci < 0 or ci >= len(self._param_names):
            return False
        return str(self._param_names[ci]).strip().upper() in ("-RUGOSIDADE", "RUGOSIDADE")

    def _roughness_options_for_col(self, ci: int):
        if self._roughness_components:
            return [str(c.get("final", "")) for c in self._roughness_components if str(c.get("final", "")).strip()]
        options = _unique_preserve(self._combo_options_for_col(ci))
        return options if options else list(self._default_roughness)

    def _is_valid_roughness_value(self, ci: int, value: str):
        text = str(value or "").strip()
        if not text:
            return True
        if self._roughness_components:
            # Aceita tanto o valor 'final' quanto o nome legado de componente
            finals = {str(c.get("final", "")) for c in self._roughness_components}
            comp_names = {str(c.get("name", "")) for c in self._roughness_components}
            return text in finals or text in comp_names
        _base, selected = _parse_roughness_value(text)
        if not selected:
            return False
        allowed = {item.casefold() for item in self._default_roughness}
        return all(item.casefold() in allowed for item in selected)

    def _combo_style_for_value(self, ri: int, ci: int, value: str):
        if self._is_roughness_col(ci):
            ok = self._is_valid_roughness_value(ci, value)
        else:
            base = self._cb_opts.get((ri, ci), [])
            _, ok = _match_opt(base, value)
        if value and not ok:
            return "Error.TCombobox"
        if value != self._original.get((ri, ci), ""):
            return "Changed.TCombobox"
        return "Dark.TCombobox"

    def _style_combo_entry(self, entry, ri: int, ci: int, base_bg):
        current = entry.get()
        param = self._param_names[ci] if 0 <= ci < len(self._param_names) else ""
        if self._is_blocked_by_material(ri, ci):
            entry.config(bg=BG, fg=MUTED)
            return
        if param in self._autofill_only_params:
            changed = current != self._original.get((ri, ci), "")
            entry.config(bg=base_bg, fg=ACCENT if changed else MUTED)
            return
        if self._is_roughness_col(ci):
            ok = self._is_valid_roughness_value(ci, current)
        else:
            base = self._cb_opts.get((ri, ci), [])
            _, ok = _match_opt(base, current)
        if current and not ok:
            entry.config(bg=ERR, fg=FG)
        elif current != self._original.get((ri, ci), ""):
            entry.config(bg=CHANGED, fg=CHG_FG)
        else:
            entry.config(bg=base_bg, fg=FG)

    def _render_combo_entry(self, parent, ri: int, ci: int, value: str, x: int, y: int, width: int, height: int, base_bg):
        entry = tk.Entry(parent, bg=base_bg, fg=FG, insertbackground=FG, font=("Segoe UI", 8), relief="flat")
        entry.insert(0, value or "")
        entry.place(x=x, y=y, width=width, height=height)
        self._widgets[(ri, ci)] = entry
        self._style_combo_entry(entry, ri, ci, base_bg)

        _param = self._param_names[ci] if 0 <= ci < len(self._param_names) else ""
        if _param in self._autofill_only_params:
            entry.config(cursor="arrow", takefocus=0)
            entry.bind("<Key>", lambda e: "break")
            return entry

        def _open(_event=None):
            if self._is_blocked_by_material(ri, ci):
                self._warn_blocked_by_material(ri)
                return "break"
            if self._is_roughness_col(ci):
                self._open_roughness_picker(ri, ci, base_bg)
                return "break"
            self._activate_combo_editor(ri, ci, parent, x, y, width, height, base_bg)
            return "break"

        entry.bind("<Button-1>", _open)
        entry.bind("<F4>", _open)
        entry.bind("<Alt-Down>", _open)
        return entry

    def _activate_combo_editor(self, ri: int, ci: int, parent, x: int, y: int, width: int, height: int, base_bg):
        if self._is_roughness_col(ci):
            self._open_roughness_picker(ri, ci, base_bg)
            return
        current = self._widgets.get((ri, ci))
        if isinstance(current, ttk.Combobox):
            return
        raw_value = current.get() if current is not None else ""
        options = list(self._cb_opts.get((ri, ci), []))
        matched, found = _match_opt(options, raw_value)
        display = matched if found else raw_value
        values = list(options)
        if display and display not in values:
            values = [display] + values

        if current is not None:
            current.destroy()

        var = tk.StringVar(value=display)
        combo = ttk.Combobox(parent, textvariable=var, values=values, style=self._combo_style_for_value(ri, ci, display), font=("Segoe UI", 8), state="readonly")
        combo.place(x=x, y=y, width=width, height=height)
        self._widgets[(ri, ci)] = combo

        _autofill_cis = set()
        for _rule in self._autofill_rules:
            _trigger = str(_rule.get("trigger_param", "-DESCRICAO"))
            if _trigger in self._param_names:
                _autofill_cis.add(self._param_names.index(_trigger))
        if "-DESCRICAO" in self._param_names:
            _autofill_cis.add(self._param_names.index("-DESCRICAO"))

        finished = {"done": False}

        def _finish(value=None, apply_desc=True):
            if finished["done"]:
                return
            finished["done"] = True
            final_value = combo.get() if value is None else value
            try:
                combo.destroy()
            except Exception:
                pass
            self._render_combo_entry(parent, ri, ci, final_value, x, y, width, height, base_bg)
            if apply_desc and ci in _autofill_cis:
                self._autofill_from_description(ri, final_value, ci)
            if apply_desc and self._param_names[ci] == "-MATERIAL":
                self._apply_material_rules(ri)
                self._apply_welded_default(ri)
            if apply_desc and self._param_names[ci] == "-TRAT. SUPERFICIAL":
                self._automatic_surfaces.pop(ri, None)

        combo.bind("<<ComboboxSelected>>", lambda _event=None: _finish(combo.get(), True))
        combo.bind("<Escape>", lambda _event=None: (_finish(raw_value, False), "break"))
        # FocusOut sem seleção explícita → restaura valor original (não commita o hover)
        combo.bind("<FocusOut>", lambda _event=None: self.after(100, lambda: _finish(raw_value, False)))
        combo.focus_set()
        self.after_idle(lambda: combo.event_generate("<Button-1>"))

    def _open_roughness_picker(self, ri: int, ci: int, base_bg: str):
        widget = self._widgets.get((ri, ci))
        if widget is None:
            return

        current_value = str(widget.get() or "")
        components = self._roughness_components

        top = tk.Toplevel(self)
        top.title("Selecionar rugosidade")
        top.configure(bg=BG)
        top.resizable(False, False)
        top.transient(self)
        top.grab_set()

        panel = tk.Frame(top, bg=BG, padx=14, pady=12)
        panel.pack(fill="both", expand=True)

        tk.Label(
            panel,
            text="Selecione a combinacao de rugosidade:",
            bg=BG,
            fg=FG,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(anchor="w", pady=(0, 10))

        valid_finals = {str(c.get("final", "")) for c in components if c.get("final")}
        # Suporte legado: se valor atual for nome de componente, converte para final
        display_current = current_value
        for c in components:
            if str(c.get("name", "")) == current_value:
                display_current = str(c.get("final", current_value))
                break
        selected_var = tk.StringVar(value=display_current if display_current in valid_finals else "")

        list_frame = tk.Frame(panel, bg=BG)
        list_frame.pack(anchor="w", fill="x")

        for comp in components:
            name = str(comp.get("name", ""))
            final = str(comp.get("final", ""))
            values = list(comp.get("values", []))
            display = final if final else (_format_roughness_value(values[0], values) if values else "")
            row = tk.Frame(list_frame, bg=BG)
            row.pack(fill="x", pady=1)
            tk.Radiobutton(
                row,
                text=display,
                variable=selected_var,
                value=final,  # salva o valor 'final', nao o nome do componente
                bg=BG,
                fg=FG,
                selectcolor=ROW,
                activebackground=BG,
                activeforeground=ACCENT,
                font=("Segoe UI", 9),
                anchor="w",
                relief="flat",
                highlightthickness=0,
            ).pack(side="left")

        tk.Frame(panel, bg=ALT, height=1).pack(fill="x", pady=(12, 0))

        btns = tk.Frame(panel, bg=BG)
        btns.pack(anchor="e", pady=(8, 0))

        def _on_apply():
            final_value = selected_var.get()
            w = self._widgets.get((ri, ci))
            if w is not None:
                w.delete(0, "end")
                w.insert(0, final_value)
                self._style_combo_entry(w, ri, ci, base_bg)
            top.destroy()

        apply_btn = self._button(btns, "Aplicar", _on_apply, accent=True)
        apply_btn.grid(row=0, column=2)
        cancel_btn = self._button(btns, "Cancelar", top.destroy)
        cancel_btn.grid(row=0, column=1, padx=(0, 8))
        clear_btn = self._button(btns, "Limpar", lambda: selected_var.set(""))
        clear_btn.grid(row=0, column=0, padx=(0, 8))

        top.bind("<Escape>", lambda _e: top.destroy())
        top.update_idletasks()
        pos_x = self.winfo_rootx() + (self.winfo_width() - top.winfo_reqwidth()) // 2
        pos_y = self.winfo_rooty() + (self.winfo_height() - top.winfo_reqheight()) // 2
        top.geometry(f"+{max(0, pos_x)}+{max(0, pos_y)}")

    def _build_grid(self):
        self._clear_grid_host()
        self._widgets.clear()
        self._original.clear()
        self._cb_opts.clear()

        outer = tk.Frame(self._grid_host, bg=BG, highlightthickness=1, highlightbackground=ROW)
        outer.grid(row=0, column=0, sticky="nsew")
        outer.grid_columnconfigure(0, weight=1)
        outer.grid_rowconfigure(0, weight=1)

        vsb = ttk.Scrollbar(outer, orient="vertical", style="Dark.Vertical.TScrollbar")
        hsb = ttk.Scrollbar(outer, orient="horizontal", style="Dark.Horizontal.TScrollbar")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0, yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        vsb.config(command=canvas.yview)
        hsb.config(command=canvas.xview)

        inner = tk.Frame(canvas, bg=BG)
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _event=None: canvas.config(scrollregion=canvas.bbox("all")))
        canvas.bind("<MouseWheel>", lambda event: canvas.yview_scroll(int(-1 * event.delta / 120), "units"))

        xs = []
        x = 0
        for width in self._param_widths:
            xs.append(x)
            x += width + GRID_GAP
        total_w = max(x - GRID_GAP, max(720, canvas.winfo_width()))

        for ci, header in enumerate(self._param_headers):
            tk.Label(inner, text=header, bg=ACCENT, fg=BG, font=("Segoe UI", 8, "bold")).place(x=xs[ci], y=0, width=self._param_widths[ci], height=HDR_H)

        if not self._parts:
            empty_card = tk.Frame(inner, bg=ROW, highlightthickness=1, highlightbackground=ALT)
            empty_card.place(x=0, y=HDR_H + 14, width=max(500, total_w - 20), height=92)
            tk.Label(
                empty_card,
                text="Nenhuma peca valida encontrada no primeiro nivel do grupo ativo.",
                bg=ROW,
                fg=FG,
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            ).pack(fill="x", padx=12, pady=(12, 4))
            tk.Label(
                empty_card,
                text="Revise o grupo no CATIA e use 'Puxar pecas'. Itens _COM, _FIX e _MOV sao ignorados por regra.",
                bg=ROW,
                fg=MUTED,
                font=("Segoe UI", 9),
                anchor="w",
                justify="left",
            ).pack(fill="x", padx=12)
            inner.config(width=total_w, height=HDR_H + 124)
            return

        for ri, (part_name, part_obj) in enumerate(self._parts):
            y = HDR_H + GRID_GAP + ri * (ROW_H + GRID_GAP)
            base_bg = ROW if ri % 2 == 0 else ALT

            for ci, param in enumerate(self._param_names):
                if param == "PECA":
                    value = part_name
                    exists = True
                else:
                    value = catia_get(part_obj, param)
                    exists = value is not None

                self._original[(ri, ci)] = value if value is not None else ""
                ctype = self._param_ctypes[ci]

                if not exists:
                    widget = tk.Entry(inner, font=("Segoe UI", 8), relief="flat", disabledbackground=WARN, disabledforeground=BG)
                    widget.insert(0, "AUSENTE")
                    widget.config(state="disabled")
                    widget.place(x=xs[ci], y=y, width=self._param_widths[ci], height=ROW_H)
                    self._widgets[(ri, ci)] = widget
                    continue

                if ctype == 0:
                    widget = tk.Entry(inner, font=("Segoe UI", 8), relief="flat", disabledbackground=ACCENT if ci == 0 else base_bg, disabledforeground=BG if ci == 0 else MUTED)
                    widget.insert(0, value or "")
                    widget.config(state="disabled")
                    widget.place(x=xs[ci], y=y, width=self._param_widths[ci], height=ROW_H)
                    self._widgets[(ri, ci)] = widget
                    continue

                if ctype == 1:
                    original = value or ""
                    widget = tk.Entry(inner, bg=base_bg, fg=FG, insertbackground=FG, font=("Segoe UI", 8), relief="flat")
                    widget.insert(0, original)
                    widget.place(x=xs[ci], y=y, width=self._param_widths[ci], height=ROW_H)
                    self._widgets[(ri, ci)] = widget

                    def _key_release(_event, _entry=widget, _orig=original, _bg=base_bg):
                        changed = _entry.get() != _orig
                        _entry.config(bg=CHANGED if changed else _bg, fg=CHG_FG if changed else FG)

                    widget.bind("<KeyRelease>", _key_release)
                    continue

                options = self._combo_options_for_col(ci)
                raw = value or ""
                if param == "-TRAT. SUPERFICIAL":
                    raw = surface_label(raw, self._standard)
                if self._is_roughness_col(ci):
                    original = self._roughness_comp_to_display(raw)
                else:
                    original, _ = _match_opt(options, raw)
                self._original[(ri, ci)] = original
                self._cb_opts[(ri, ci)] = list(options)
                self._render_combo_entry(inner, ri, ci, original, xs[ci], y, self._param_widths[ci], ROW_H, base_bg)

        total_h = HDR_H + GRID_GAP + len(self._parts) * (ROW_H + GRID_GAP) + GRID_GAP
        inner.config(width=total_w, height=total_h)

    def _find_record(self, field: str, value: str):
        normalized = value.strip().casefold()
        for record in self._records:
            current = str(record.get(field, "")).strip().casefold()
            if current and current == normalized:
                return record
        return None

    def _set_cell_value_from_autofill(self, ri: int, ci: int, new_value: str, base_bg: str):
        if self._param_names[ci] == "-TRAT. SUPERFICIAL":
            new_value = surface_label(new_value, self._standard)
        widget = self._widgets.get((ri, ci))
        if widget is None:
            return
        original = self._original.get((ri, ci), "")
        if (ri, ci) in self._cb_opts:
            if self._is_roughness_col(ci):
                matched = self._roughness_comp_to_display(new_value)
            else:
                matched, _ = _match_opt(self._cb_opts.get((ri, ci), []), new_value)
            widget.config(state="normal")
            widget.delete(0, "end")
            widget.insert(0, matched)
            self._style_combo_entry(widget, ri, ci, base_bg)
            return
        widget.config(state="normal")
        widget.delete(0, "end")
        widget.insert(0, new_value)
        widget.config(bg=CHANGED if new_value != original else base_bg, fg=CHG_FG if new_value != original else FG)

    def _autofill_from_description(self, ri: int, description: str, trigger_ci: int = -1):
        if not description:
            return
        for rule in self._autofill_rules:
            trigger_param = str(rule.get("trigger_param", "-DESCRICAO"))
            if trigger_ci >= 0 and trigger_param in self._param_names:
                if self._param_names.index(trigger_param) != trigger_ci:
                    continue
            match_field = rule.get("database_match_field") or self._cfg.get("database_key_field")
            record = self._find_record(match_field, description)
            if record is None:
                continue
            base_bg = ROW if ri % 2 == 0 else ALT
            for target in rule.get("targets", []):
                target_param = str(target.get("target_param", ""))
                if target_param not in self._param_names:
                    continue
                ci = self._param_names.index(target_param)
                field = str(target.get("database_field", ""))
                new_value = str(record.get(field, ""))
                self._set_cell_value_from_autofill(ri, ci, new_value, base_bg)
            # Regra 01: limpar e bloquear params proibidos pelo material preenchido
            for mat_rule in self._material_restrictions:
                mat = self._material_for_row(ri).upper()
                if mat not in {str(m).upper() for m in mat_rule.get("materials", [])}:
                    continue
                for param in mat_rule.get("block_params", []):
                    if param not in self._param_names:
                        continue
                    bci = self._param_names.index(param)
                    self._set_cell_value_from_autofill(ri, bci, "", base_bg)
                    w = self._widgets.get((ri, bci))
                    if w is not None:
                        self._style_combo_entry(w, ri, bci, base_bg)
            # Regra 02: aplicar tratamento termico padrao por material
            for mat_rule in self._material_defaults:
                mat = self._material_for_row(ri).upper()
                if mat not in {str(m).upper() for m in mat_rule.get("materials", [])}:
                    continue
                for param, value in mat_rule.get("defaults", {}).items():
                    if param not in self._param_names:
                        continue
                    bci = self._param_names.index(param)
                    self._set_cell_value_from_autofill(ri, bci, str(value), base_bg)
            self._automatic_surfaces.pop(ri, None)
            self._apply_welded_default(ri)
            return

    def _pull_parts(self):
        if self._is_busy:
            return
        if not self._doc:
            messagebox.showerror("EngetakXBP", "Nenhum grupo ativo foi carregado.")
            return
        self._begin_busy("Atualizando lista de pecas...")
        try:
            self._refresh_view()
            self._set_status(f"Atualizado com {len(self._parts)} peca(s).", OK_CLR if self._parts else WARN)
        finally:
            self._end_busy()

    def _create_missing_parameters(self):
        if self._is_busy:
            return
        if not self._parts:
            messagebox.showinfo("EngetakXBP", "Nenhuma peca carregada.")
            return

        todo = []
        for part_name, part in self._parts:
            missing = [
                ci for ci in range(len(self._param_names))
                if self._param_names[ci] != "PECA" and not catia_exists(part, self._param_names[ci])
            ]
            if missing:
                todo.append((part_name, part, missing))

        if not todo:
            messagebox.showinfo("EngetakXBP", "Todos os parametros ja existem.")
            return

        total_missing = sum(len(item[2]) for item in todo)
        if not messagebox.askyesno("EngetakXBP", f"Criar {total_missing} parametro(s) ausente(s) em {len(todo)} peca(s)?"):
            return

        errors = []
        processed = 0
        self._begin_busy("Criando parametros nas pecas...", determinate=True, maximum=len(todo))
        try:
            for idx, (part_name, part, missing) in enumerate(todo, start=1):
                self._step_busy(idx - 1, f"Criando parametros: {idx}/{len(todo)} - {part_name}")
                try:
                    create_missing_user_parameters(part, [self._param_names[ci] for ci in missing])
                    processed += 1
                except Exception as exc:
                    _LOGGER.exception("Falha ao criar parametros em %s", part_name)
                    errors.append(f"{part_name}: {exc}")
                finally:
                    self._step_busy(idx)
            self._refresh_view()
        finally:
            self._end_busy()

        save_hint = "\n\nOs parametros foram criados na sessao do CATIA. Salve o conjunto (Arquivo > Gerenciamento de salvamento) para gravar as pecas."
        if errors:
            messagebox.showwarning("EngetakXBP", f"{processed} peca(s) processada(s).\n\n" + "\n".join(errors) + save_hint)
            self._set_status(f"Criacao concluida com {len(errors)} erro(s).", WARN)
        else:
            messagebox.showinfo("EngetakXBP", f"Parametros criados em {processed} peca(s)." + save_hint)
            self._set_status(f"Parametros criados em {processed} peca(s). Salve o conjunto no CATIA.", OK_CLR)

    def _apply_changes(self):
        if self._is_busy:
            return

        group_fix_mov = str(self._group_fix_mov_var.get() or "").strip().upper()
        if group_fix_mov not in ("FIX", "MOV"):
            self._set_status("Defina FIX ou MOV no cabecalho antes de aplicar.", WARN)
            try:
                if self._group_fix_mov_combo is not None:
                    self._group_fix_mov_combo.focus_set()
            except Exception:
                pass
            messagebox.showwarning(
                "EngetakXBP",
                "Antes de aplicar, defina o campo FIXO/MOVEL do grupo no cabecalho.",
            )
            return

        group_diffs = []
        group_fields = [
            (self._group_param_names["group_name"], str(self._group_name_var.get() or "").strip()),
            (self._group_param_names["type_pt"], str(self._group_type_pt_var.get() or "").strip()),
            (self._group_param_names["type_en"], str(self._group_type_en_var.get() or "").strip()),
            (self._group_param_names["type_it"], str(self._group_type_it_var.get() or "").strip()),
            (self._group_param_names["fix_mov"], group_fix_mov),
        ]
        for param, current in group_fields:
            original = str(self._group_param_original.get(param, "") or "").strip()
            if current != original:
                group_diffs.append((param, current))

        diffs = []
        for (ri, ci), original in self._original.items():
            if self._param_ctypes[ci] == 0:
                continue
            widget = self._widgets.get((ri, ci))
            if widget is None:
                continue
            current = widget.get()
            if current in ("AUSENTE", original):
                continue
            diffs.append((ri, ci, self._parts[ri][1], self._param_names[ci], current))

        group_fix_mov_targets = []  # FIX/MOV e parametro do grupo, nao propagado para pecas

        if not group_diffs and not diffs:
            messagebox.showinfo("EngetakXBP", "Nenhuma alteracao para aplicar.")
            return

        total_ops = len(group_diffs) + len(diffs)
        if not messagebox.askyesno("EngetakXBP", f"Aplicar {total_ops} alteracao(oes) no CATIA?\n\nDepois, salve o conjunto no CATIA para gravar em disco."):
            return

        saved = 0
        errors = []
        self._begin_busy("Aplicando alteracoes no CATIA...", determinate=True, maximum=total_ops)
        try:
            step = 0
            for param, value in group_diffs:
                self._step_busy(step, f"Aplicando grupo: {step + 1}/{total_ops}")
                try:
                    catia_set_or_create(self._doc.Product, param, value)
                    self._group_param_original[param] = value
                    saved += 1
                except Exception as exc:
                    errors.append(f"GRUPO / {param}: {exc}")
                finally:
                    step += 1
                    self._step_busy(step)

            for idx, (ri, ci, part, param, value) in enumerate(diffs, start=1):
                self._step_busy(step, f"Aplicando: {step + 1}/{total_ops}")
                try:
                    catia_set(part, param, value)
                    base_bg = ROW if ri % 2 == 0 else ALT
                    self._original[(ri, ci)] = value
                    widget = self._widgets[(ri, ci)]
                    if (ri, ci) in self._cb_opts:
                        self._style_combo_entry(widget, ri, ci, base_bg)
                    else:
                        widget.config(bg=base_bg, fg=FG)
                    saved += 1
                except Exception as exc:
                    errors.append(f"{self._parts[ri][0]} / {param}: {exc}")
                finally:
                    step += 1
                    self._step_busy(step)

        finally:
            self._end_busy()

        if errors:
            messagebox.showwarning("EngetakXBP", f"{saved} alteracao(oes) aplicada(s).\n\n" + "\n".join(errors) + "\n\nSalve o conjunto para gravar em disco.")
        else:
            messagebox.showinfo("EngetakXBP", f"{saved} alteracao(oes) aplicada(s) no CATIA.\n\nSalve o conjunto para gravar em disco.")
        self._set_status(f"{saved} alteracao(oes) aplicada(s).", OK_CLR if not errors else WARN)

    def _show_error(self, message: str):
        _LOGGER.error(message)
        self._clear_grid_host()
        for child in self._group_frame.winfo_children():
            child.destroy()
        self._set_status(message.splitlines()[0], ERR)
        panel = tk.Frame(self._grid_host, bg=BG)
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(0, weight=1)
        tk.Label(panel, text=message, bg=BG, fg=FG, font=("Segoe UI", 10), justify="center", wraplength=760).pack(expand=True)

    def _set_status(self, text: str, color: str = MUTED):
        self._lbl_status.config(text=text, fg=color)