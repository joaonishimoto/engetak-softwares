import tkinter as tk
from version import APP_VERSION
from tkinter import messagebox

from colors import ACCENT, ALT, BG, BTN_NEG, FG, MUTED, ROW
import licensing


class SoftwareChooserApp(tk.Tk):

    def __init__(self, payload, days_left, options):
        super().__init__()
        self.title(f"ENGETAK XBP {APP_VERSION}")
        self.configure(bg=BG)
        self.geometry("760x500")
        self.minsize(680, 460)

        self._license_payload = payload
        self._license_days = days_left
        self._options = list(options)

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=14, pady=14)

        header = tk.Frame(root, bg=BG)
        header.pack(fill="x")

        tk.Label(
            header,
            text="ENGETAK XBP",
            bg=BG,
            fg=ACCENT,
            font=("Segoe UI", 16, "bold"),
            anchor="w",
        ).pack(side="left")

        lic_text, lic_color = licensing.format_status(self._license_payload, self._license_days)
        tk.Label(
            header,
            text=lic_text,
            bg=BG,
            fg=lic_color,
            font=("Segoe UI", 9),
            anchor="e",
        ).pack(side="right")

        tk.Frame(root, bg=ACCENT, height=2).pack(fill="x", pady=(6, 10))

        tk.Label(
            root,
            text="Escolha o software para iniciar:",
            bg=BG,
            fg=FG,
            font=("Segoe UI", 10),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        grid = tk.Frame(root, bg=BG)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        for idx, option in enumerate(self._options):
            disabled = bool(option.get("disabled", False))
            card_bg  = "#252828" if disabled else ROW
            card_hl  = "#2C2F2F" if disabled else ALT
            fg_title = "#4A5555" if disabled else ACCENT
            fg_sub   = "#3A4545" if disabled else FG
            fg_hint  = "#3A4545" if disabled else MUTED

            card = tk.Frame(grid, bg=card_bg, highlightthickness=1, highlightbackground=card_hl,
                            cursor="arrow" if disabled else "hand2")
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=6, pady=6)
            grid.rowconfigure(idx // 2, weight=1)

            inner = tk.Frame(card, bg=card_bg)
            inner.place(relx=0.5, rely=0.5, anchor="center")

            tk.Label(inner, text=option["title"], bg=card_bg, fg=fg_title, font=("Segoe UI", 14, "bold")).pack()
            tk.Label(inner, text=option["subtitle"], bg=card_bg, fg=fg_sub, font=("Segoe UI", 9)).pack(pady=(4, 0))
            hint_text = "Em breve" if disabled else option.get("hint", "")
            tk.Label(inner, text=hint_text, bg=card_bg, fg=fg_hint, font=("Segoe UI", 8,
                     "italic" if disabled else "normal")).pack(pady=(8, 0))

            if disabled:
                continue  # sem eventos de hover/click

            def _on_enter(_event=None, frame=card, host=inner):
                frame.configure(bg=ALT, highlightbackground=ACCENT)
                host.configure(bg=ALT)
                for w in host.winfo_children():
                    w.configure(bg=ALT)

            def _on_leave(_event=None, frame=card, host=inner):
                frame.configure(bg=ROW, highlightbackground=ALT)
                host.configure(bg=ROW)
                for w in host.winfo_children():
                    w.configure(bg=ROW)

            def _on_click(_event=None, factory=option["factory"]):
                self._start_module(factory)

            for w in (card, inner):
                w.bind("<Enter>", _on_enter)
                w.bind("<Leave>", _on_leave)
                w.bind("<Button-1>", _on_click)
            for w in inner.winfo_children():
                w.bind("<Enter>", _on_enter)
                w.bind("<Leave>", _on_leave)
                w.bind("<Button-1>", _on_click)

        footer = tk.Frame(root, bg=BG)
        footer.pack(fill="x", pady=(8, 0))
        tk.Label(
            footer,
            text="Engetak Next",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="e",
        ).pack(side="right")

    def _start_module(self, factory):
        self.destroy()
        try:
            app = factory()
            if hasattr(app, "set_license"):
                app.set_license(self._license_payload, self._license_days)
            app.mainloop()
            # Se o modulo solicitou voltar ao chooser, recria a tela inicial
            if getattr(app, "_wants_back", False):
                new_chooser = SoftwareChooserApp(
                    self._license_payload, self._license_days, self._options
                )
                new_chooser.mainloop()
        except Exception as exc:
            messagebox.showerror("Engetak Next", f"Falha ao abrir modulo:\n\n{exc}")

    def _on_close(self):
        self.destroy()
