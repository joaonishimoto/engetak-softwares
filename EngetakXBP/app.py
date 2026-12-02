import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_FROZEN_DIR = getattr(sys, "_MEIPASS", None)
for _path in (
    _FROZEN_DIR,
    _HERE,
    os.path.join(_HERE, "shared"),
    os.path.join(_HERE, "windows"),
):
    if _path and _path not in sys.path:
        sys.path.insert(0, _path)

# Initialize logging infrastructure
from logging_config import get_log_file_path, get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)
from version import APP_VERSION

logger.info("=== EngetakXBP %s iniciando ===", APP_VERSION)

import licensing
from tkinter import messagebox
from profile_runtime import ProfileError, get_profile
from windows.engetak3d_parameters import Engetak3DParametersApp
from windows.engetak2d_formats import Engetak2DFormatsApp
from windows.software_chooser import SoftwareChooserApp


def main():
    try:
        logger.info("Validando perfil assinado.")
        get_profile()
        logger.info("Perfil assinado validado.")
    except ProfileError as exc:
        logger.exception("Inicializacao bloqueada pelo perfil.")
        messagebox.showerror("EngetakXBP", f"Inicializacao bloqueada.\n\n{exc}\n\nInstale um perfil XBP assinado pela autoridade autorizada.")
        return
    logger.info("Validando licenca local.")
    try:
        payload, days_left = licensing.require_license(parent=None)
    except SystemExit:
        logger.info("Ativacao cancelada pelo usuario.")
        raise
    logger.info("Licenca validada; criando launcher.")
    chooser = SoftwareChooserApp(
        payload,
        days_left,
        options=[
            {
                "title": "PARAMETROS 3D",
                "subtitle": "Preencher parametros das pecas por grupo",
                "hint": "Modulo 3D",
                "factory": Engetak3DParametersApp,
            },
            {
                "title": "FORMATOS 2D",
                "subtitle": "Puxar dados do 3D para legendas do drawing",
                "hint": "Modulo 2D",
                "factory": Engetak2DFormatsApp,
            },
        ],
    )
    logger.info("Launcher criado; iniciando loop Tk.")
    chooser.mainloop()
    logger.info("Loop Tk encerrado normalmente.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        logger.exception("Erro inesperado na inicializacao.")
        try:
            messagebox.showerror("EngetakXBP", "Erro inesperado. Detalhes no log:\n" + str(get_log_file_path()))
        except Exception:
            pass
        raise