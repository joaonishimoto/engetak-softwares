from types import SimpleNamespace
import json
from pathlib import Path

import pytest

import engetak2d_formats as formats
from xbp_naming import explain_xbp_name, parse_xbp_name, resolve_name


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
    assert formats._cfg_sheet_type_markers()["OXICORTE"] == [
        "comp-cut", "comp-oxicut", "comp-laser-cut", "comp-water-cut",
    ]


@pytest.mark.parametrize("legend", ["comp-oxicut", "comp-laser-cut.1", "COMP-WATER-CUT"])
def test_cut_legends_identify_oxycut_even_with_old_profile(monkeypatch, legend):
    monkeypatch.setattr(formats, "PROFILE_2D", {"sheet_processing": {"sheet_type_markers": {"oxycut": ["comp-cut"]}}})
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    views = [SimpleNamespace(Components=[SimpleNamespace(Name=legend)])]
    document = SimpleNamespace(Sheets=SimpleNamespace(Item=lambda index: SimpleNamespace(Views=views)))
    assert formats._detect_sheet_type(document, 1) == "OXICORTE"


@pytest.mark.parametrize("left,right,expected_d,expected_s", [
    ("010S20335AF", "010D20335AF", "26903646P010D20339", "26903646P010S20339"),
    ("00000000000", "010D20335AF", "26903646P010D20339", ""),
    ("010S20335AF", "00000000000", "", "26903646P010S20339"),
    ("00000000000", "010Z20335AF", "26903646P010Z20339", ""),
])
def test_cut_legend_names_from_assembly(left, right, expected_d, expected_s):
    parsed = parse_xbp_name(f"26903646_M-{left}-{right}-ASS-A00-F2U")
    assert resolve_name("name_cut_d", parsed) == expected_d
    assert resolve_name("name_cut_s", parsed) == expected_s


def test_cut_legend_requires_assembly_name():
    parsed = parse_xbp_name("26903646_M-010S20335AF-010D20335AF-002-A00-F2U.CATPart")
    with pytest.raises(ValueError, match="grupo ASS"):
        resolve_name("name_cut_d", parsed)


def _oxycut_app(monkeypatch, component_names, part_view=False):
    from unittest.mock import Mock
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    monkeypatch.setattr(formats, "PROFILE_2D", profile["format_2d"])
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    fields = {name: {} for name in component_names}
    components = [SimpleNamespace(Name=name + ".1") for name in component_names]
    # Sem vista da peca: so Background View e Main View (linhas coladas do ZW).
    views = [SimpleNamespace(Name="Background View", Components=components, Scale2=1.0),
             SimpleNamespace(Name="Main View", Components=[], Scale2=1.0)]
    sheet = SimpleNamespace(Name="OXI", Views=views, Activate=lambda: None)
    document = SimpleNamespace(Name="X.CATDrawing", Sheets=SimpleNamespace(Item=lambda index: sheet), Activate=lambda: None)
    app = object.__new__(formats.Engetak2DFormatsApp)
    app._doc, app._catia = document, object()
    app._sheets = [{"lin": 1, "name": "OXI", "type": "OXICORTE"}]
    app._log = Mock()
    app._cached_param_get = lambda root, doc, parameter: None
    if part_view:
        part = SimpleNamespace(Name="26903646_M-010S20335AF-010D20335AF-002-A00-F2U.CATPart")
        monkeypatch.setattr(formats, "get_3d_root_for_sheet", lambda *args: (object(), part, None))
    else:
        monkeypatch.setattr(formats, "get_3d_root_for_sheet",
                            lambda *args: (None, None, "Nenhuma vista generativa encontrada na folha."))

    def write(doc, index, component, key, value, **kwargs):
        if component not in fields:
            return False
        fields[component][key] = value
        return True
    monkeypatch.setattr(formats, "set_field_any_view", write)
    return app, fields


@pytest.mark.parametrize("legend", ["comp-oxicut", "comp-laser-cut", "comp-water-cut"])
def test_oxycut_sheet_without_part_view_is_filled_from_assembly(monkeypatch, legend):
    app, fields = _oxycut_app(monkeypatch, ["comp-label-ass", legend])
    group = SimpleNamespace(Name="26903646_M-010S20335AF-010D20335AF-ASS-A00-F2U.CATProduct")
    context = {"root_obj": object(), "doc3d": group, "doc_name": group.Name}
    cache = {"txt-work-order": "26903646", "txt-operation": "OP010 D-S T02"}
    summary = app._process_sheet(1, "OXI", sheet_pos=3, group_context=context,
                                 group_label_cache=cache, sheet_type="OXICORTE")
    assert summary["without_3d_view"] is True
    assert summary["doc3d_name"] == ""
    assert fields[legend] == {"txt-name-cut-d": "26903646P010D20339", "txt-name-cut-s": "26903646P010S20339"}
    label = fields["comp-label-ass"]
    assert label["txt-work-order"] == "26903646"
    assert label["txt-operation"] == "OP010 D-S T02"
    assert label["txt-sheet"] == "3"
    assert label["txt-scale"] == "1:1"


def test_oxycut_sheet_with_part_view_still_reads_assembly_name(monkeypatch):
    app, fields = _oxycut_app(monkeypatch, ["comp-label-ass", "comp-oxicut"], part_view=True)
    group = SimpleNamespace(Name="26903646_M-00000000000-010Z20335AF-ASS-A00-F2U.CATProduct")
    context = {"root_obj": object(), "doc3d": group, "doc_name": group.Name}
    summary = app._process_sheet(1, "OXI", group_context=context, sheet_type="OXICORTE")
    assert summary["without_3d_view"] is False
    assert fields["comp-oxicut"] == {"txt-name-cut-d": "26903646P010Z20339", "txt-name-cut-s": ""}


def test_oxycut_sheet_without_part_view_and_without_assembly_explains(monkeypatch):
    app, fields = _oxycut_app(monkeypatch, ["comp-label-ass", "comp-oxicut"])
    with pytest.raises(RuntimeError, match="oxicorte sem vista 3D e sem folha de conjunto"):
        app._process_sheet(1, "OXI", group_context={}, sheet_type="OXICORTE")
    assert fields == {"comp-label-ass": {}, "comp-oxicut": {}}


def test_part_sheet_without_3d_view_still_fails(monkeypatch):
    app, fields = _oxycut_app(monkeypatch, ["comp-label-part"])
    app._sheets[0]["type"] = "PECA"
    with pytest.raises(RuntimeError, match="Nenhuma vista generativa"):
        app._process_sheet(1, "OXI", group_context={"root_obj": object()}, sheet_type="PECA")


def test_cut_legends_are_not_written_on_other_sheet_types():
    mapping = {"component": "comp-oxicut", "sheet_type": "oxycut"}
    assert formats._component_applies_to_sheet(mapping, "OXICORTE")
    assert not formats._component_applies_to_sheet(mapping, "PECA")
    assert not formats._component_applies_to_sheet(mapping, "CONJUNTO")
    assert not formats._component_applies_to_sheet({"component": "comp-label-part", "sheet_type": "any"}, "OXICORTE")
    assert formats._component_applies_to_sheet({"component": "comp-label-ass", "sheet_type": "any"}, "OXICORTE")


def test_builtin_cut_mappings_complete_an_old_profile(monkeypatch):
    monkeypatch.setattr(formats, "PROFILE_2D", {"component_mappings": [{"component": "comp-label-ass"}]})
    names = [item["component"] for item in formats._cfg_component_mappings()]
    assert names == ["comp-label-ass", "comp-oxicut", "comp-laser-cut", "comp-water-cut"]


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
    assert resolve_name("group_work_order", parsed) == prefix.upper()
    piece = parse_xbp_name(FEEDBACK_02.replace("26903646", prefix).replace("ASS", "002"))
    assert resolve_name("name_part_d", piece) == f"{prefix.upper()}P040D10019002"


def test_mixed_suffixes_between_sides_are_rejected():
    assert parse_xbp_name(FEEDBACK_02.replace("040D10015WW", "040D10015AF")) is None


@pytest.mark.parametrize("name,reason", [
    (FEEDBACK_02, ""),
    (FEEDBACK_02 + ".CATProduct", ""),
    (FEEDBACK_02.replace("26903646", "1234567890"), "1 a 9"),
    (FEEDBACK_02.replace("_M-", "-"), "_M-"),
    (FEEDBACK_02.replace("040D10015WW", "040D10015AF"), "sufixos diferentes"),
    (FEEDBACK_02.replace("040D10015WW", "050D10015WW"), "operacao diferente"),
    (FEEDBACK_02.replace("040S10015WW", "040S1001XWW"), "bloco S"),
    (FEEDBACK_02.replace("040S10015WW", "040D10015WW"), "posicao errada"),
    (FEEDBACK_02.replace("040S10015WW", "00000000000").replace("040D10015WW", "00000000000"), "zerados"),
    (FEEDBACK_02 + ".stp", "extensao"),
])
def test_explain_xbp_name_matches_parser(name, reason):
    explanation = explain_xbp_name(name)
    assert (explanation == "") == (parse_xbp_name(name) is not None)
    if reason:
        assert reason in explanation


def test_invalid_name_error_says_which_part_failed():
    name = FEEDBACK_02.replace("040D10015WW", "040D10015AF")
    with pytest.raises(ValueError, match="sufixos diferentes nos lados S \\(WW\\) e D \\(AF\\)"):
        resolve_name("group_operation", parse_xbp_name(name), raw_name=name)


def test_repeated_field_warnings_are_collapsed():
    message = "Nome XBP invalido: sufixos diferentes."
    warns = [f"comp-label-ass.txt-{i}: {message}" for i in range(13)] + ["Parametro -MASSA nao encontrado no 3D.", "a.b: outra"]
    collapsed = formats._collapse_repeated_warnings(warns)
    assert collapsed[0].startswith(message + " (13 campos: comp-label-ass.txt-0, comp-label-ass.txt-1")
    assert collapsed[1:] == ["Parametro -MASSA nao encontrado no 3D.", "a.b: outra"]


class _FakeSheet:
    def __init__(self, name, fail_final=False):
        self._name = name
        self.fail_final = fail_final

    @property
    def Name(self):
        return self._name

    @Name.setter
    def Name(self, value):
        if self.fail_final and not value.startswith("__ENGETAK_TMP_") and value != self.original:
            raise RuntimeError("nome travado")
        self._name = value


class _FakeSheets:
    def __init__(self, sheets):
        self._sheets = sheets
        for sheet in sheets:
            sheet.original = sheet.Name

    def Item(self, index):
        return self._sheets[index - 1]


def _rename_app(sheets, infos):
    from unittest.mock import Mock
    return SimpleNamespace(_doc=SimpleNamespace(Sheets=_FakeSheets(sheets)), _sheets=infos, _log=Mock())


def test_fiat_numbering_counts_only_recognized_sheets():
    sheets = [_FakeSheet("Folha A"), _FakeSheet("Sem tipo"), _FakeSheet("Folha C")]
    infos = [{"lin": 1, "name": "Folha A", "type": "CONJUNTO"},
             {"lin": 2, "name": "Sem tipo", "type": "NAO_IDENTIFICADO"},
             {"lin": 3, "name": "Folha C", "type": "PECA"}]
    app = _rename_app(sheets, infos)
    plan = formats._plan_fiat_renames(app._doc, infos)
    assert [(lin, target) for lin, _old, target in plan] == [(1, "01_COMPL"), (3, "02_PARTI")]
    assert formats.Engetak2DFormatsApp._rename_sheets_fiat(app, plan) == 2
    assert [sheet.Name for sheet in sheets] == ["01_COMPL", "Sem tipo", "02_PARTI"]


def test_failed_rename_restores_original_name():
    sheets = [_FakeSheet("Folha A", fail_final=True)]
    infos = [{"lin": 1, "name": "Folha A", "type": "CONJUNTO"}]
    app = _rename_app(sheets, infos)
    assert formats.Engetak2DFormatsApp._rename_sheets_fiat(app) == 0
    assert sheets[0].Name == "Folha A"
    assert infos[0]["name"] == "Folha A"


def test_pull_confirmation_shows_dates_and_renames():
    text = formats._pull_confirmation_text([(1, "Folha A", "01_COMPL")], {"date": "15.11.2026", "date_rev": ""})
    assert "Data do desenho: 15.11.2026" in text
    assert "Data de revisao: (vazia)" in text
    assert "Folha A -> 01_COMPL" in text
    assert "Nenhuma folha" in formats._pull_confirmation_text([], {"date": "x", "date_rev": "y"})


def _fake_docs(*names):
    docs = [SimpleNamespace(Name=name) for name in names]
    return SimpleNamespace(Documents=SimpleNamespace(Count=len(docs), Item=lambda i: docs[i - 1])), docs


def test_open_3d_lookup_prefers_exact_name():
    app, docs = _fake_docs("G-ASS-A00-XBP.CATProduct", "G-ASS-A00-XBP_old.CATProduct")
    assert formats._find_open_3d(app, "G-ASS-A00-XBP.CATProduct") is docs[0]


def test_open_3d_lookup_refuses_ambiguous_partial_match():
    app, _docs = _fake_docs("G-ASS-A00-XBP_v1.CATProduct", "G-ASS-A00-XBP_v2.CATProduct")
    assert formats._find_open_3d(app, "G-ASS-A00-XBP.CATProduct") is None


def test_open_3d_lookup_accepts_single_partial_match():
    app, docs = _fake_docs("G-ASS-A00-XBP_v1.CATProduct", "Outro.CATPart")
    assert formats._find_open_3d(app, "G-ASS-A00-XBP.CATProduct") is docs[0]


def test_settings_live_in_localappdata_and_bad_json_is_settings_error(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    path = Path(formats._settings_path())
    assert path.parent == tmp_path / "Engetak" / "EngetakXBP"
    path.write_text("{quebrado", encoding="utf-8")
    with pytest.raises(formats.SettingsError, match="JSON invalido"):
        formats.reload_settings()
    path.unlink()
    formats.reload_settings()


def test_invalid_date_message_is_in_portuguese(monkeypatch, tmp_path):
    monkeypatch.setattr(formats, "_settings_path", lambda: str(tmp_path / "settings.json"))
    with pytest.raises(ValueError, match="Use DD.MM.AAAA"):
        formats.save_settings({"date": "2026-11-15"})


def test_qa_accepts_oxycut_sheet_without_part_view(monkeypatch):
    app, fields = _oxycut_app(monkeypatch, ["comp-label-ass", "comp-laser-cut"])
    group = SimpleNamespace(Name="26903646_M-010S20335AF-010D20335AF-ASS-A00-F2U.CATProduct")
    context = {"root_obj": object(), "doc3d": group, "doc_name": group.Name}
    fields["comp-laser-cut"].update({"txt-name-cut-d": "26903646P010D20339", "txt-name-cut-s": "ERRADO"})
    monkeypatch.setattr(formats, "get_field_any_view",
                        lambda doc, index, component, key, **kwargs: fields.get(component, {}).get(key))
    mismatches = app._qa_check_sheet(1, "OXI", 1, context, {})
    cut = [item for item in mismatches if item[0].startswith("comp-laser-cut")]
    assert cut == [("comp-laser-cut.txt-name-cut-s", "26903646P010S20339", "ERRADO")]


def test_sheet_name_problem_by_sheet_type():
    from xbp_naming import sheet_name_problem
    group = document_name() + ".CATProduct"
    part = document_name(item="002") + ".CATPart"
    assert sheet_name_problem("CONJUNTO", group) == ""
    assert sheet_name_problem("PECA", part) == ""
    assert sheet_name_problem("OXICORTE", group) == ""
    assert "ASS" in sheet_name_problem("CONJUNTO", part)
    assert "peca" in sheet_name_problem("PECA", group)
    assert sheet_name_problem("PECA", "Part1.CATPart")


def test_sheets_with_wrong_name_are_skipped_not_closed():
    group = document_name() + ".CATProduct"
    sheets = [
        {"lin": 1, "name": "01_COMPL", "type": "CONJUNTO", "doc3d_name": group},
        {"lin": 2, "name": "02_PARTI", "type": "PECA", "doc3d_name": document_name(item="002") + ".CATPart"},
        {"lin": 3, "name": "03_PARTI", "type": "PECA", "doc3d_name": "Peca_errada.CATPart"},
        {"lin": 4, "name": "04_PARTI", "type": "OXICORTE", "doc3d_name": ""},
        {"lin": 5, "name": "05_PARTI", "type": "PECA", "doc3d_name": ""},
        {"lin": 6, "name": "X", "type": "NAO_IDENTIFICADO", "doc3d_name": "Peca_errada.CATPart"},
    ]
    problems = formats._sheets_with_name_problem(sheets, {"doc_name": group})
    assert list(problems) == [3]
    assert problems[3][0] == "Peca_errada"

    # Oxicorte sem vista usa o nome do conjunto: conjunto errado tambem pula a folha.
    problems = formats._sheets_with_name_problem(sheets, {"doc_name": "Product1.CATProduct"})
    assert sorted(problems) == [3, 4]

    text = formats._pull_confirmation_text([], {"date": "x", "date_rev": "y"}, skipped=problems, sheets=sheets)
    assert "2 folha(s) NAO serao preenchidas" in text
    assert "03_PARTI: Peca_errada" in text
    assert "Nenhum arquivo sera fechado" in text


def test_oxycut_name_check_uses_assembly_not_part_view():
    group = document_name() + ".CATProduct"
    sheets = [{"lin": 1, "name": "01_PARTI", "type": "OXICORTE", "doc3d_name": "Chapa_ZW.CATPart"}]
    # Peca da vista com nome qualquer: oxicorte le o conjunto, entao preenche.
    assert formats._sheets_with_name_problem(sheets, {"doc_name": group}) == {}
    assert list(formats._sheets_with_name_problem(sheets, {"doc_name": "Product1.CATProduct"})) == [1]


def test_open_assembly_is_used_when_drawing_has_no_assembly_sheet(monkeypatch):
    monkeypatch.setattr(formats, "_iter", lambda collection: iter(collection))
    group = SimpleNamespace(Name=document_name() + ".CATProduct", Product=object())
    part = SimpleNamespace(Name=document_name(item="002") + ".CATPart")
    other = SimpleNamespace(Name="Product1.CATProduct")
    assert formats._find_open_group(SimpleNamespace(Documents=[part, other, group])) is group
    second = SimpleNamespace(Name=document_name(operation="020") + ".CATProduct")
    assert formats._find_open_group(SimpleNamespace(Documents=[group, second])) is None
    assert formats._find_open_group(SimpleNamespace(Documents=[part, other])) is None
