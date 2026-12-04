import os
import re

_DOCUMENT = re.compile(
    r"(?P<prefix>[A-Z0-9]{1,9})_M-(?P<left>[A-Z0-9]+)-(?P<right>[A-Z0-9]+)-"
    r"(?P<item>ASS|\d{3})-(?P<revision>[A-Z]\d{2})-(?P<ending>F2U|XBP|FFF)", re.IGNORECASE
)
_CODE = re.compile(
    r"(?P<op>\d{3})(?P<side>[DSZ])(?P<index>\d)(?P<assembly_group>\d{3})"
    r"(?P<marker>5)(?P<suffix>[A-Z]{2})", re.IGNORECASE
)

GROUP_SOURCES = frozenset({
    "group_operation", "group_ass", "group_work_order", "name_m_ass_d", "name_m_ass_s",
    "name_ass_d", "name_ass_s", "name_cut_d", "name_cut_s", "plate_label", "plate_op", "plate_t0", "plate_grp_mid",
})
NAME_SOURCES = GROUP_SOURCES | {"name_part_d", "name_part_s"}


def parse_xbp_name(raw_name):
    name = os.path.basename(str(raw_name).strip())
    base, extension = os.path.splitext(name)
    if extension:
        if extension.lower() not in (".catpart", ".catproduct", ".catdrawing"):
            return None
        name = base
    match = _DOCUMENT.fullmatch(name)
    if match is None:
        return None
    codes = {}
    for segment, allowed in ((match["left"], {"S"}), (match["right"], {"D", "Z"})):
        if segment == "00000000000":
            continue
        code_match = _CODE.fullmatch(segment)
        if code_match is None:
            return None
        code = {key: value.upper() for key, value in code_match.groupdict().items()}
        if code["side"] not in allowed:
            return None
        code["group"] = code["index"] + code["assembly_group"] + code["marker"]
        codes[code["side"]] = code
    if not codes or ("Z" in codes and "S" in codes):
        return None
    if len(codes) == 2:
        left, right = codes["S"], codes["D"]
        if any(left[key] != right[key] for key in ("op", "index", "assembly_group", "marker", "suffix")):
            return None
    return {
        "prefix": match["prefix"].upper(), "item": match["item"].upper(), "project": "XBP",
        "has_d": "D" in codes, "has_s": "S" in codes, "has_z": "Z" in codes,
        "code_d": codes.get("D"), "code_s": codes.get("S"), "code_z": codes.get("Z"),
    }


def explain_xbp_name(raw_name):
    """Explica por que um nome nao e um nome XBP valido. Retorna "" quando e valido."""
    name = os.path.basename(str(raw_name or "").strip())
    if not name:
        return "documento 3D sem nome"
    base, extension = os.path.splitext(name)
    if extension:
        if extension.lower() not in (".catpart", ".catproduct", ".catdrawing"):
            return f"extensao {extension} nao suportada"
        name = base
    match = _DOCUMENT.fullmatch(name)
    if match is None:
        prefix = name.split("_", 1)[0]
        if "_M-" not in name:
            return "falta o separador _M- depois da OS"
        if not re.fullmatch(r"[A-Z0-9]{1,9}", prefix, re.IGNORECASE):
            return f"OS '{prefix}' deve ter de 1 a 9 letras ou numeros"
        return "formato esperado OS_M-BLOCO_S-BLOCO_D-ITEM-REVISAO-FINAL (ex.: 26903646_M-040S10015WW-040D10015WW-ASS-A00-XBP)"
    blocks = {}
    for label, segment, allowed in (("S", match["left"], {"S"}), ("D/Z", match["right"], {"D", "Z"})):
        if segment == "00000000000":
            continue
        code_match = _CODE.fullmatch(segment)
        if code_match is None:
            return f"bloco {label} '{segment}' fora do padrao OOO{label[0]}IGGG5LL (operacao, lado, indice, grupo, 5 e duas letras)"
        if code_match["side"].upper() not in allowed:
            return f"bloco {label} '{segment}' com lado {code_match['side'].upper()} na posicao errada"
        blocks[code_match["side"].upper()] = {key: value.upper() for key, value in code_match.groupdict().items()}
    if not blocks:
        return "os dois blocos estao zerados"
    if "Z" in blocks and "S" in blocks:
        return "lado Z nao pode ser usado junto com lado S"
    if len(blocks) == 2:
        left, right = blocks["S"], blocks["D"]
        if left["suffix"] != right["suffix"]:
            return f"sufixos diferentes nos lados S ({left['suffix']}) e D ({right['suffix']})"
        for key, label in (("op", "operacao"), ("index", "indice"), ("assembly_group", "grupo")):
            if left[key] != right[key]:
                return f"{label} diferente nos lados S ({left[key]}) e D ({right[key]})"
    return ""


def sheet_name_problem(sheet_type, raw_name):
    """Motivo para NAO preencher uma folha pelo nome do 3D ligado a ela. "" quando o nome serve.

    CONJUNTO exige o nome do grupo (item ASS); PECA exige nome de peca (item numerico).
    OXICORTE so exige um nome XBP valido (os campos de corte leem o conjunto).
    """
    reason = explain_xbp_name(raw_name)
    if reason:
        return reason
    parsed = parse_xbp_name(raw_name)
    if parsed is None:
        return "nome fora do padrao XBP"
    kind = str(sheet_type or "").strip().upper()
    if kind == "CONJUNTO" and parsed["item"] != "ASS":
        return f"folha de conjunto ligada a uma peca (item {parsed['item']}, esperado ASS)"
    if kind == "PECA" and parsed["item"] == "ASS":
        return "folha de peca ligada ao conjunto (item ASS, esperado numero da peca)"
    return ""


def resolve_name(source_type, parsed, side="d", settings=None, raw_name=None):
    if parsed is None:
        reason = explain_xbp_name(raw_name) if raw_name is not None else ""
        detail = f": {reason}" if reason else ""
        raise ValueError(f"Nome XBP invalido{detail}.")
    settings = settings or {}
    if source_type in GROUP_SOURCES and parsed["item"] != "ASS":
        raise ValueError("Campo de conjunto exige nome do grupo ASS, nao nome de peca.")
    if source_type.startswith("name_part") and parsed["item"] == "ASS":
        raise ValueError("Nome de peca exige item numerico, nao ASS.")
    primary = parsed["code_d"] or parsed["code_s"] or parsed["code_z"]
    sides = "D-S" if parsed["has_d"] and parsed["has_s"] else primary["side"]
    if source_type == "group_operation":
        device = "GRIPPER " if primary["suffix"] == "ZR" else "T"
        return f"OP{primary['op']} {sides} {device}{int(primary['index']):02d}"
    if source_type == "group_ass":
        return f"COMPL/ASSEMBLY/CONJUNTO {primary['assembly_group']} {sides}"
    if source_type == "group_work_order":
        return parsed["prefix"]
    destination = "s" if source_type.endswith("_s") else side.lower()
    code = parsed["code_s"] if destination == "s" else parsed["code_d"] or parsed["code_z"]
    if code is None:
        return ""
    if source_type.startswith("name_cut"):
        # Folha de oxicorte/laser/agua: le o nome do CONJUNTO, 'P' e '9' fixos.
        # O final (numero da peca) fica para o projetista preencher.
        return f"{parsed['prefix']}P{code['op']}{code['side']}{code['index']}{code['assembly_group']}9"
    if source_type.startswith("name_part"):
        return f"{parsed['prefix']}P{code['op']}{code['side']}{code['index']}{code['assembly_group']}9{parsed['item']}"
    if source_type.startswith("name_m_ass"):
        return f"C{code['op']}{code['side']}{code['index']}000{code['marker']}{code['suffix']}"
    if source_type.startswith("name_ass"):
        return f"C{code['op']}{code['side']}{code['group']}{code['suffix']}"
    if source_type == "plate_label":
        return str(settings.get("plate_" + code["side"].lower(), {"D": "FDA", "S": "FSA", "Z": "OSS"}[code["side"]]))
    if source_type == "plate_op":
        return code["op"]
    if source_type == "plate_t0":
        if code["suffix"] == "ZR":
            return "G20X"
        return f"T{int(code['index']):02d}"
    if source_type == "plate_grp_mid":
        return code["assembly_group"]
    raise ValueError(f"Fonte de nome nao suportada: {source_type}")