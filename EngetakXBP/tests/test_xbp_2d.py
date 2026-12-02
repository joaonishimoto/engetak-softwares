from types import SimpleNamespace
import json
from pathlib import Path

import pytest

import engetak2d_formats as formats
from xbp_naming import parse_xbp_name, resolve_name


def document_name(mode="DS", suffix="AF", item="ASS", operation="010"):
    left = f"{operation}S20335{suffix}" if "S" in mode else "00000000000"
    side = "Z" if mode == "Z" else "D"
    right = f"{operation}{side}20335{suffix}" if "D" in mode or mode == "Z" else "00000000000"
    return f"26903646_M-{left}-{right}-{item}-A00-F2U"


@pytest.mark.parametrize("extension", ["", ".CATProduct"])
def test_feedback_01_assembly_name_and_plates(extension):
    parsed = parse_xbp_name("26903646_M-018S20045AF-018D20045AF-ASS-A00-XBP" + extension)
    assert parsed is not None
    assert resolve_name("group_operation", parsed) == "OP018 D-S T02"
    assert resolve_name("group_ass", parsed) == "COMPL/ASSEMBLY/CONJUNTO 004 D-S"
    assert resolve_name("group_work_order", parsed) == "26903646"
    for side, label in (("d", "FDA"), ("s", "FSA")):
        assert resolve_name("name_ass_" + side, parsed) == f"C018{side.upper()}20045AF"
        assert resolve_name("name_m_ass_" + side, parsed) == f"C018{side.upper()}20005AF"
        assert resolve_name("plate_label", parsed, side) == label
        assert resolve_name("plate_op", parsed, side) == "018"
        assert resolve_name("plate_t0", parsed, side) == "T02"
        assert resolve_name("plate_grp_mid", parsed, side) == "004"


@pytest.mark.parametrize("item", ["002", "003"])
def test_feedback_01_normal_and_tassello_names(item):
    parsed = parse_xbp_name(f"26903646_M-018S20045AF-018D20045AF-{item}-A00-XBP.CATPart")
    assert parsed is not None
    assert resolve_name("name_part_d", parsed) == f"26903646P018D20049{item}"
    assert resolve_name("name_part_s", parsed) == f"26903646P018S20049{item}"


def test_qa_name_with_b_revision_fff_and_nonzero_codes():
    parsed = parse_xbp_name("99999999_M-777S98885ZR-00000000000-005-B00-FFF.CATPart")
    assert parsed is not None
    assert parsed["code_s"] == {
        "op": "777", "side": "S", "index": "9", "assembly_group": "888",
        "marker": "5", "suffix": "ZR", "group": "98885",
    }
    assert resolve_name("name_part_d", parsed) == ""
    assert resolve_name("name_part_s", parsed) == "99999999P777S98889005"
    with pytest.raises(ValueError, match="grupo ASS"):
        resolve_name("group_operation", parsed)
    assert resolve_name("name_part_s", parse_xbp_name(
        "99999999_M-777S98885ZR-00000000000-005-B00-FFF.CATPart"
    )) == "99999999P777S98889005"


@pytest.mark.parametrize("language", ["it", "en", "pt"])
@pytest.mark.parametrize("sheet_type,item,component_base", [
    ("CONJUNTO", "ASS", "comp-name-ass"),
    ("PECA", "002", "comp-name-part"),
    ("PECA", "003", "comp-name-tassello"),
])
def test_feedback_01_sheet_fields_and_plate_insertion(monkeypatch, language, sheet_type, item, component_base):
    from unittest.mock import Mock
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    monkeypatch.setattr(formats, "PROFILE_2D", profile["format_2d"])
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    monkeypatch.setattr(formats, "get_front_view_scale", lambda *args: "1:1")
    fields = {}
    components = []

    def add_component(name):
        fields.setdefault(name, {})
        component = SimpleNamespace(Name=name + ".1", GetModifiableObject=lambda key: fields[name].setdefault(key, SimpleNamespace(Text="")))
        components.append(component)
        return component

    for name in ["comp-label-ass", component_base + "-" + language] + (["comp-label-part"] if item != "ASS" else []):
        add_component(name)
    view = SimpleNamespace(Components=components)
    sheet = SimpleNamespace(Name="Feedback", PaperSize=3, Views=[view], Activate=lambda: None)
    document = SimpleNamespace(Name="Feedback.CATDrawing", Sheets=SimpleNamespace(Item=lambda index: sheet), Activate=lambda: None)
    app = object.__new__(formats.Engetak2DFormatsApp)
    app._doc, app._catia = document, object()
    app._sheets = [{"lin": 1, "name": "Feedback", "type": sheet_type}]
    app._log = Mock()
    parameters = {
        "-MATERIAL": "SAE 1045", "-RUGOSIDADE": "", "-TRAT. SUPERFICIAL": "", "-FIXO OU MOVEL": "MOV",
        "-DESCRICAO ITALIANO": "TASSELLO", "-DESCRICAO INGLES": "REST MYLAR", "-DESCRICAO PORTUGUES": "APOIO",
        "-TIPO ITALIANO": "APPOGGIO", "-TIPO INGLES": "LOCATOR", "-TIPO PORTUGUES": "APOIO",
    }
    app._cached_param_get = lambda root, doc, parameter: parameters.get(parameter)
    name = f"26903646_M-018S20045AF-018D20045AF-{item}-A00-XBP"
    doc3d = SimpleNamespace(Name=name + (".CATProduct" if item == "ASS" else ".CATPart"))
    monkeypatch.setattr(formats, "get_3d_root_for_sheet", lambda *args: (object(), doc3d, ""))
    monkeypatch.setattr(formats, "_get_background_view", lambda *args: view)
    def write(doc, index, component, key, value, **kwargs):
        if component not in fields:
            return False
        fields[component].setdefault(key, SimpleNamespace(Text="")).Text = value
        return True
    monkeypatch.setattr(formats, "set_field_any_view", write)
    def synchronize(doc, index, family, expected, coordinates=None):
        if expected and expected not in fields:
            add_component(expected)
        return "inserida" if expected else "sem_parametro"
    monkeypatch.setattr(formats, "_sync_visual_component", synchronize)
    group = SimpleNamespace(Name="26903646_M-018S20045AF-018D20045AF-ASS-A00-XBP.CATProduct")
    context = {"root_obj": object(), "doc3d": group, "doc_name": group.Name}
    app._process_sheet(1, "Feedback", group_context=context, sheet_type=sheet_type)
    assert fields["comp-label-ass"]["txt-operation"].Text == "OP018 D-S T02"
    assert fields["comp-label-ass"]["txt-ass"].Text == "COMPL/ASSEMBLY/CONJUNTO 004 D-S"
    assert fields["comp-label-ass"]["txt-work-order"].Text == "26903646"
    for side in ("d", "s"):
        assert fields["comp-label-ass"]["txt-name-ass-" + side].Text == f"C018{side.upper()}20045AF"
        assert fields["comp-label-ass"]["txt-name-m-ass-" + side].Text == f"C018{side.upper()}20005AF"
        target = component_base + "-" + language
        if item == "ASS":
            assert fields[target]["txt-name-ass-" + side].Text == f"C018{side.upper()}20045AF"
            plate = "comp-plate-" + side
            assert fields[plate]["txt-plate-" + side + "-1"].Text == ("FDA" if side == "d" else "FSA")
            assert fields[plate]["txt-plate-" + side + "-2"].Text == "018"
            assert fields[plate]["txt-plate-" + side + "-3"].Text == "T02"
            assert fields[plate]["txt-plate-" + side + "-4"].Text == "004"
        else:
            expected = f"26903646P018{side.upper()}20049{item}"
            assert fields[target]["txt-name-part-" + side].Text == expected
            assert fields["comp-label-part"]["txt-name-part-" + side].Text == expected
    assert not [call for call in app._log.call_args_list if call.args[0] == "WARN"]


@pytest.mark.parametrize("names,expected", [
    (["comp-cut"], "OXICORTE"),
    (["COMP-CUT.1"], "OXICORTE"),
    (["comp-label-part", "comp-cut.1"], "OXICORTE"),
    (["comp-label-ass", "comp-cut"], "OXICORTE"),
    (["comp-label-part"], "PECA"),
    (["comp-label-ass"], "CONJUNTO"),
    (["OXICUT"], "NAO_IDENTIFICADO"),
    ([], "NAO_IDENTIFICADO"),
    (["user-comp-cut", "comp-cutter"], "NAO_IDENTIFICADO"),
    (["user-comp-cut", "comp-cut.2"], "OXICORTE"),
])
def test_oxycut_classification_requires_comp_cut(monkeypatch, names, expected):
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    monkeypatch.setattr(formats, "PROFILE_2D", profile["format_2d"])
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    views = [SimpleNamespace(Components=[]),
             SimpleNamespace(Components=[SimpleNamespace(Name=name) for name in names])]
    document = SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: SimpleNamespace(Views=views)))
    assert formats._detect_sheet_type(document, 1) == expected


def test_oxycut_default_marker_is_comp_cut(monkeypatch):
    monkeypatch.setattr(formats, "PROFILE_2D", {})
    assert formats._cfg_sheet_type_markers()["OXICORTE"] == ["comp-cut"]


def test_unknown_sheet_is_not_renamed_as_oxycut():
    from unittest.mock import Mock
    sheet = SimpleNamespace(Name="Folha original")
    app = SimpleNamespace(
        _doc=SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: sheet)),
        _sheets=[{"lin": 1, "name": sheet.Name, "type": "NAO_IDENTIFICADO"}],
        _log=Mock(),
    )
    assert formats.Engetak2DFormatsApp._rename_sheets_fiat(app) == 0
    assert sheet.Name == "Folha original"
    app._log.assert_called_once()


@pytest.mark.parametrize("mode,display", [("DS", "D-S"), ("D", "D"), ("S", "S"), ("Z", "Z")])
@pytest.mark.parametrize("suffix,operation_device,plate_device", [("AF", "T02", "T02"), ("ZR", "GRIPPER 02", "G20X")])
def test_operations_and_plates(mode, display, suffix, operation_device, plate_device):
    parsed = parse_xbp_name(document_name(mode, suffix) + ".CATProduct")
    assert resolve_name("group_operation", parsed) == f"OP010 {display} {operation_device}"
    assert resolve_name("group_ass", parsed) == f"COMPL/ASSEMBLY/CONJUNTO 033 {display}"
    assert resolve_name("group_work_order", parsed) == "26903646"
    destination = "s" if mode == "S" else "d"
    assert resolve_name("plate_t0", parsed, destination) == plate_device
    assert resolve_name("plate_op", parsed, destination) == "010"
    assert resolve_name("plate_grp_mid", parsed, destination) == "033"


@pytest.mark.parametrize("side", ["D", "S", "Z"])
def test_names_from_slides(side):
    parsed = parse_xbp_name(document_name(side))
    destination = "s" if side == "S" else "d"
    assert resolve_name("name_m_ass_" + destination, parsed) == f"C010{side}20005AF"
    assert resolve_name("name_ass_" + destination, parsed) == f"C010{side}20335AF"
    piece = parse_xbp_name(document_name(side, item="002"))
    assert resolve_name("name_part_" + destination, piece) == f"26903646P010{side}20339002"
    absent = "d" if destination == "s" else "s"
    assert resolve_name("name_part_" + absent, piece) == ""


@pytest.mark.parametrize("name", [
    "invalid", document_name().replace("5AF", "5A1"),
    document_name().replace("26903646", "1234567890"),
    document_name().replace("26903646", "2690-646"),
    document_name().replace("010D", "020D"),
    document_name().replace("010D", "010Z"),
    document_name().replace("ASS", "99"), document_name() + "-extra",
    document_name().replace("010S20335AF", "invalid"),
    document_name().replace("010S20335AF", "00000000000").replace("010D20335AF", "00000000000"),
])
def test_invalid_names_do_not_partially_parse(name):
    assert parse_xbp_name(name) is None


def test_group_context_wins_even_when_part_name_parses():
    app = object.__new__(formats.Engetak2DFormatsApp)
    part = SimpleNamespace(Name=document_name("D", item="002", operation="099") + ".CATPart")
    context = {"doc_name": document_name("S", "ZR") + ".CATProduct"}
    value = app._resolve_mapping_value(None, None, "Sheet1", {"type": "group_operation"}, doc3d=part, group_context=context)
    assert value == "OP010 S GRIPPER 02"
    with pytest.raises(RuntimeError, match="Grupo 3D nao localizado"):
        app._resolve_mapping_value(None, None, "Sheet1", {"type": "group_operation"}, doc3d=part)


def test_piece_is_not_valid_group_source():
    with pytest.raises(ValueError, match="grupo ASS"):
        resolve_name("group_operation", parse_xbp_name(document_name(item="002")))


@pytest.mark.parametrize("paper,roughness,surface", [
    (2, (980, 90), (980, 70)), (3, (630, 90), (630, 70)),
    (4, (385, 65), (385, 45)), (5, (380, 230), (380, 210)),
])
def test_revised_coordinates(monkeypatch, paper, roughness, surface):
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    monkeypatch.setattr(formats, "PROFILE_2D", profile["format_2d"])
    sheet = SimpleNamespace(PaperSize=paper)
    assert formats._get_roughness_xy(sheet) == roughness
    assert formats._component_xy("surface", sheet) == surface
    if paper in (4, 5):
        with pytest.raises(RuntimeError, match="nao definida"):
            formats._get_fix_mov_xy(sheet)


def test_settings_are_independent_and_dates_are_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(formats, "_settings_path", lambda: str(tmp_path / "settings.json"))
    monkeypatch.setattr(formats, "_SETTINGS", {})
    formats.reload_settings()
    assert formats._get_setting("project") == "PROGETTO/PROJECT/PROJETO: FIAT"
    formats.save_settings({"date": "01.11.2026", "date_rev": "15.11.2026"})
    formats.reload_settings()
    assert formats._get_setting("date") == "01.11.2026"
    assert formats._get_setting("date_rev") == "15.11.2026"
    with pytest.raises(ValueError):
        formats.save_settings({"date": "31.02.2026"})


def test_managed_component_names_do_not_match_user_annotations():
    assert formats._managed_name("comp-chemi-black.1", ["comp-chemi-black"])
    assert not formats._managed_name("user-comp-chemi-black", ["comp-chemi-black"])
    assert not formats._managed_name("comp-chemi-black-note", ["comp-chemi-black"])


def test_template_validation_precedes_component_deletion(monkeypatch):
    from unittest.mock import Mock
    component = SimpleNamespace(Name="comp-chemi-black.1")
    view = SimpleNamespace(Components=[component])
    sheet = SimpleNamespace(Views=[view])
    document = SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: sheet))
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    monkeypatch.setattr(formats, "_get_component_view", lambda *args: None)
    delete = Mock()
    monkeypatch.setattr(formats, "_delete_components_by_predicate", delete)
    with pytest.raises(RuntimeError, match="preservados"):
        formats._sync_visual_component(document, 1, ["comp-chemi-black", "comp-white-ral"], "comp-white-ral", (980, 70))
    delete.assert_not_called()


def test_existing_component_is_repositioned_without_duplication(monkeypatch):
    from unittest.mock import Mock
    component = SimpleNamespace(Name="comp-chemi-black.1", x=0, y=0)
    sheet = SimpleNamespace(Views=[SimpleNamespace(Components=[component])])
    document = SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: sheet))
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    insert = Mock()
    monkeypatch.setattr(formats, "_insert_plate_component", insert)
    assert formats._sync_visual_component(document, 1, ["comp-chemi-black"], "comp-chemi-black", (385, 45)) == "ja_correta"
    assert (component.x, component.y) == (385, 45)
    insert.assert_not_called()


def test_component_sync_is_idempotent_and_preserves_annotations(monkeypatch):
    annotation = SimpleNamespace(Name="user-comp-white-ral")
    components = [SimpleNamespace(Name="comp-chemi-black.1"), SimpleNamespace(Name="comp-white-ral.2"), annotation]
    sheet = SimpleNamespace(Views=[SimpleNamespace(Components=components)])
    document = SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: sheet))
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    monkeypatch.setattr(formats, "_get_component_view", lambda *args: object())
    monkeypatch.setattr(formats, "_get_background_view", lambda *args: object())

    def delete(doc, index, predicate):
        components[:] = [component for component in components if not predicate(component.Name)]

    def insert(doc, index, name, x, y):
        component = SimpleNamespace(Name=name + ".1", x=x, y=y)
        components.append(component)
        return component

    monkeypatch.setattr(formats, "_delete_components_by_predicate", delete)
    monkeypatch.setattr(formats, "_insert_plate_component", insert)
    family = ["comp-chemi-black", "comp-white-ral"]
    assert formats._sync_visual_component(document, 1, family, "comp-white-ral", (980, 70)) == "substituida"
    assert len(components) == 2
    assert formats._sync_visual_component(document, 1, family, "comp-white-ral", (980, 70)) == "ja_correta"
    assert len(components) == 2
    assert formats._sync_visual_component(document, 1, family, None) == "removida"
    assert components == [annotation]


def test_piece_parameters_never_fall_back_to_group():
    app = object.__new__(formats.Engetak2DFormatsApp)
    app._cached_param_get = lambda root, document, parameter: None
    with pytest.raises(RuntimeError, match="nao encontrado"):
        app._resolve_mapping_value(object(), None, "Sheet", {"type": "param", "param": "-MATERIAL"},
                                   group_context={"root_obj": object(), "doc3d": object()})


def test_sheet_processing_inserts_surface_and_roughness(monkeypatch):
    from unittest.mock import Mock
    app = object.__new__(formats.Engetak2DFormatsApp)
    sheet = SimpleNamespace(PaperSize=4, Activate=lambda: None)
    app._doc = SimpleNamespace(Activate=lambda: None, Sheets=SimpleNamespace(Item=lambda index: sheet))
    app._catia = object()
    app._sheets = [{"name": "Peca", "type": "PECA"}]
    app._log = Mock()
    app._cached_param_get = lambda root, doc, parameter: {
        "-RUGOSIDADE": "0 (6.3)", "-TRAT. SUPERFICIAL": "LARANJA RAL 2004"
    }.get(parameter)
    part = SimpleNamespace(Name=document_name("D", item="002") + ".CATPart")
    monkeypatch.setattr(formats, "get_3d_root_for_sheet", lambda *args: (object(), part, ""))
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    config = dict(profile["format_2d"], component_mappings=[])
    monkeypatch.setattr(formats, "PROFILE_2D", config)
    synchronize = Mock(return_value="inserida")
    monkeypatch.setattr(formats, "_sync_visual_component", synchronize)
    summary = app._process_sheet(1, "Peca", sheet_type="PECA")
    assert summary["roughness"]["component"] == "comp-roughness-2"
    assert summary["surface"]["component"] == "comp-orange-ral"
    assert synchronize.call_args_list[0].args[-1] == (385, 65)
    assert synchronize.call_args_list[1].args[-1] == (385, 45)


def test_native_2d_window_constructs_without_catia(monkeypatch):
    monkeypatch.setattr(formats.Engetak2DFormatsApp, "_connect", lambda self: None)
    window = formats.Engetak2DFormatsApp()
    try:
        window.withdraw()
        window.update_idletasks()
        assert any(button.cget("text") == "Configuracoes" for button in window._action_buttons)
    finally:
        window.destroy()


def test_visual_qa_catches_missing_duplicate_and_misplaced_component(monkeypatch):
    components = []
    sheet = SimpleNamespace(Views=[SimpleNamespace(Components=components)])
    document = SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: sheet))
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    family = ["comp-white-ral", "comp-chemi-black"]
    assert formats._visual_mismatches(document, 1, family, "comp-white-ral", (980, 70))
    components.append(SimpleNamespace(Name="comp-white-ral.1", x=0, y=0))
    assert "Posicao" in formats._visual_mismatches(document, 1, family, "comp-white-ral", (980, 70))[0][0]
    components[0].x, components[0].y = 980, 70
    assert not formats._visual_mismatches(document, 1, family, "comp-white-ral", (980, 70))
    components.append(SimpleNamespace(Name="comp-white-ral.2", x=980, y=70))
    assert formats._visual_mismatches(document, 1, family, "comp-white-ral", (980, 70))

FEEDBACK_02 = "26903646_M-040S10015WW-040D10015WW-ASS-A00-XBP"


@pytest.mark.parametrize("suffix", ["WW", "AF", "ZR", "QX"])
def test_any_two_letter_suffix_is_accepted(suffix):
    parsed = parse_xbp_name(FEEDBACK_02.replace("WW", suffix) + ".CATProduct")
    assert parsed is not None
    assert resolve_name("name_ass_d", parsed) == f"C040D10015{suffix}"
    assert resolve_name("name_ass_s", parsed) == f"C040S10015{suffix}"
    assert resolve_name("name_m_ass_d", parsed) == f"C040D10005{suffix}"


def test_feedback_02_ww_uses_standard_fill_not_gripper():
    parsed = parse_xbp_name(FEEDBACK_02)
    assert resolve_name("group_operation", parsed) == "OP040 D-S T01"
    assert resolve_name("group_ass", parsed) == "COMPL/ASSEMBLY/CONJUNTO 001 D-S"
    assert resolve_name("plate_t0", parsed, "d") == "T01"


def test_only_zr_is_gripper():
    parsed = parse_xbp_name(FEEDBACK_02.replace("WW", "ZR"))
    assert resolve_name("group_operation", parsed) == "OP040 D-S GRIPPER 01"
    assert resolve_name("plate_t0", parsed, "d") == "G20X"


@pytest.mark.parametrize("prefix", ["1", "26903646", "269036461", "AB12CD34", "ab12cd34z"])
def test_prefix_accepts_up_to_9_letters_or_digits(prefix):
    parsed = parse_xbp_name(FEEDBACK_02.replace("26903646", prefix))
    assert parsed is not None
    assert resolve_name("group_work_order", parsed) == prefix
    piece = parse_xbp_name(FEEDBACK_02.replace("26903646", prefix).replace("ASS", "002"))
    assert resolve_name("name_part_d", piece) == f"{prefix}P040D10019002"


def test_mixed_suffixes_between_sides_are_rejected():
    assert parse_xbp_name(FEEDBACK_02.replace("040D10015WW", "040D10015AF")) is None
