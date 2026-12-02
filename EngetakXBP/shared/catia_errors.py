"""
Exceções e helpers para integração com CATIA.
Fornece diagnosticabilidade e clareza em mensagens de erro.
"""

try:
    import win32com.client as win32
    HAS_COM = True
except ImportError:
    HAS_COM = False
    win32 = None


class CATIAError(RuntimeError):
    """Base para erros de integração CATIA."""
    pass


class CATIANotInstalledError(CATIAError):
    """CATIA não está instalado ou não pode ser acessado via COM."""
    pass


class CATIAConnectionLostError(CATIAError):
    """Conexão com CATIA foi perdida ou interrompida."""
    pass


class CATIANoActiveDocumentError(CATIAError):
    """Nenhum documento está ativo no CATIA."""
    pass


class CATIAInvalidDocumentError(CATIAError):
    """Documento ativo tem tipo inválido."""
    pass


class CATIAPropertyError(CATIAError):
    """Propriedade não encontrada ou inacessível no objeto CATIA."""
    pass


def _get_catia_safe():
    """
    Retorna objeto CATIA.Application com diagnosticabilidade completa.
    
    Raises:
        CATIANotInstalledError: CATIA não está instalado
        CATIAConnectionLostError: Conexão perdida ou interrompida
    """
    if not HAS_COM:
        raise CATIANotInstalledError(
            "Biblioteca pywin32 não está instalada.\n"
            "Execute: pip install pywin32"
        )
    
    try:
        catia = win32.GetActiveObject("CATIA.Application")
    except AttributeError:
        raise CATIANotInstalledError(
            "CATIA não está instalado ou não pode ser acessado via COM.\n"
            "Instale CATIA V5 e certifique-se de que a integração COM está ativa."
        )
    except Exception as e:
        raise CATIAConnectionLostError(
            f"Não é possível conectar ao CATIA.\n"
            f"Verifique se CATIA está aberto e acessível.\n"
            f"Detalhes: {type(e).__name__}: {e}"
        )
    
    return catia


def _get_active_document(catia):
    """
    Retorna documento ativo do CATIA com validação completa.
    
    Args:
        catia: Objeto CATIA.Application
    
    Returns:
        Document ativo
    
    Raises:
        CATIANoActiveDocumentError: Nenhum documento ativo
        CATIAError: Erro genérico de acesso
    """
    try:
        doc = catia.ActiveDocument
    except AttributeError:
        raise CATIANoActiveDocumentError(
            "Nenhum documento está ativo no CATIA.\n"
            "Abra um documento (CATDrawing, CATPart ou CATProduct) antes de continuar."
        )
    except Exception as e:
        raise CATIAError(
            f"Falha ao acessar documento ativo: {type(e).__name__}: {e}"
        )
    
    if doc is None:
        raise CATIANoActiveDocumentError(
            "Nenhum documento está ativo no CATIA.\n"
            "Abra um documento (CATDrawing, CATPart ou CATProduct) antes de continuar."
        )
    
    return doc


def _validate_document_type(doc, expected_ext=None):
    """
    Valida que o documento tem extensão esperada.
    
    Args:
        doc: Documento CATIA
        expected_ext: Set de extensões esperadas, ex: {".catdrawing", ".catproduct"}
                     Se None, aceita qualquer extensão CATIA válida
    
    Returns:
        Tuple (name, ext) — nome do arquivo e extensão
    
    Raises:
        CATIAInvalidDocumentError: Tipo de documento não é o esperado
        CATIAError: Documento sem nome identificável
    """
    try:
        name = str(getattr(doc, "Name", "")).strip()
    except Exception:
        name = ""
    
    if not name:
        raise CATIAError("Não foi possível identificar o nome do documento ativo.")
    
    # Extrair extensão
    ext_part = name.lower().split(".")
    if len(ext_part) < 2:
        raise CATIAInvalidDocumentError(
            f"Documento '{name}' não tem extensão válida.\n"
            f"Esperado: .catdrawing, .catpart ou .catproduct"
        )
    
    ext = f".{ext_part[-1]}"
    
    # Validar que é um documento CATIA
    if not ext.startswith(".cat"):
        raise CATIAInvalidDocumentError(
            f"Documento '{name}' não é um documento CATIA válido.\n"
            f"Extensão detectada: {ext}\n"
            f"Extensões suportadas: .catdrawing, .catpart, .catproduct"
        )
    
    # Validar tipo específico se esperado
    if expected_ext and ext not in expected_ext:
        expected_str = ", ".join(sorted(expected_ext))
        raise CATIAInvalidDocumentError(
            f"Documento '{name}' tem tipo {ext}.\n"
            f"Esperado um destes tipos: {expected_str}"
        )
    
    return name, ext
