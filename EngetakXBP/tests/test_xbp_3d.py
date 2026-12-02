import json
from pathlib import Path

import pytest
from types import SimpleNamespace

from standard_loader import load_company_standard, surface_component, surface_label, welded_surface
from engetak3d_parameters import Engetak3DParametersApp


def test_corporate_data_and_profile():
    standard = load_company_standard()
    assert (len(standard["records"]), len(standard["group_types"]), len(standard["roughness_components"])) == (21, 14, 10)
    assert len(standard["materials"]) == 19
    assert len(standard["surface_treatments"]) == 6
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    rules = profile["parameter_3d"]
    assert rules["material_defaults"] == []
    assert len(rules["material_restrictions"]) == 1
    assert len(rules["material_restrictions"][0]["materials"]) == 9
    targets = rules["autofill_rules"][0]["targets"]
    assert any(target["target_param"] == "-DESCRICAO ITALIANO" for target in targets)
    columns = {column["param_name"]: column for column in rules["columns"]}
    assert set(columns["-MATERIAL"]["options"]) == set(standard["materials"])
    assert set(columns["-TRAT. SUPERFICIAL"]["options"]) == set(standard["surface_treatments"].values())
    for record in standard["records"]:
        assert record["material"] in standard["materials"]
        if record["trat_superficial"]:
            assert surface_component(record["trat_superficial"], standard)


@pytest.mark.parametrize("component,label", list(load_company_standard()["surface_treatments"].items()))
def test_surface_round_trip(component, label):
    standard = load_company_standard()
    assert surface_label(component, standard) == label
    assert surface_component(label, standard) == component
    assert surface_component(component, standard) == component
    assert surface_label(label.lower(), standard) == label


def test_welded_defaults_preserve_manual_choice():
    assert welded_surface("", "FIX") == "BRANCO RAL 9010"
    assert welded_surface("", "MOV") == "LARANJA RAL 2004"
    assert welded_surface("BRANCO RAL 9010", "MOV") == "BRANCO RAL 9010"
    assert welded_surface("BRANCO RAL 9010", "MOV", "BRANCO RAL 9010") == "LARANJA RAL 2004"
    assert welded_surface("OXIDADO PRETO", "MOV", "BRANCO RAL 9010") == "OXIDADO PRETO"
    assert welded_surface("", "") == ""


def test_unknown_surface_is_not_converted_to_valid_component():
    standard = load_company_standard()
    assert surface_component("CINZA RAL 7035", standard) is None
    assert surface_label("CINZA RAL 7035", standard) == "CINZA RAL 7035"


def test_window_welded_default_uses_real_material_guard():
    changes = []
    app = SimpleNamespace(
        _param_names=["-DESCRICAO PORTUGUES", "-TRAT. SUPERFICIAL"],
        _widgets={(0, 0): SimpleNamespace(get=lambda: "SOLDADO"),
                  (0, 1): SimpleNamespace(get=lambda: "")},
        _group_fix_mov_var=SimpleNamespace(get=lambda: "FIX"),
        _automatic_surfaces={},
        _is_blocked_by_material=lambda row, column: False,
        _set_cell_value_from_autofill=lambda *args: changes.append(args),
    )
    Engetak3DParametersApp._apply_welded_default(app, 0)
    assert changes[0][2] == "BRANCO RAL 9010"
    assert app._automatic_surfaces == {0: "BRANCO RAL 9010"}
    app._is_blocked_by_material = lambda row, column: True
    changes.clear()
    Engetak3DParametersApp._apply_welded_default(app, 0)
    assert not changes


def test_window_material_rules_clear_only_blocked_existing_fields():
    changes = []
    app = SimpleNamespace(
        _param_names=["-MATERIAL", "-TRAT. SUPERFICIAL", "-TRAT. TERMICO"],
        _widgets={(0, 0): SimpleNamespace(get=lambda: "BRONZO/BRONZE"),
                  (0, 1): SimpleNamespace(get=lambda: "OXIDADO PRETO"),
                  (0, 2): SimpleNamespace(get=lambda: "AUSENTE")},
        _is_blocked_by_material=lambda row, column: column in (1, 2),
        _set_cell_value_from_autofill=lambda *args: changes.append(args),
    )
    Engetak3DParametersApp._apply_material_rules(app, 0)
    assert len(changes) == 1
    assert changes[0][:3] == (0, 1, "")


def test_native_3d_window_constructs_with_xbp_profile(monkeypatch):
    import engetak3d_parameters as parameters
    profile = json.loads((Path(__file__).parents[1] / "shared/profile_source.json").read_text(encoding="utf-8-sig"))
    monkeypatch.setattr(parameters, "get_parameter_3d_config", lambda: profile["parameter_3d"])
    monkeypatch.setattr(parameters, "get_profile_info", lambda: {"profile_id": "test-xbp", "project": "XBP"})
    monkeypatch.setattr(parameters.Engetak3DParametersApp, "_connect", lambda self: None)
    window = parameters.Engetak3DParametersApp()
    try:
        window.withdraw()
        window._build_group_header()
        window._build_grid()
        window.update_idletasks()
        window._group_type_pt_var.set("BLOCAGEM")
        assert window._group_type_it_var.get() == "BLOCCAGGIO"
        assert window._group_type_en_var.get() == "CLAMPING"
        assert "-DESCRICAO ITALIANO" in window._param_names
    finally:
        window.destroy()


class _FakeProps:
    def __init__(self):
        self.values = {}

    def Item(self, name):
        if name not in self.values:
            raise KeyError(name)
        return SimpleNamespace(Value=self.values[name])

    def CreateString(self, name, value):
        self.values[name] = value


def test_create_missing_parameters_only_touches_reference_product():
    import engetak3d_parameters as module
    reference = SimpleNamespace(UserRefProperties=_FakeProps(), Parameters=_FakeProps())
    reference.UserRefProperties.values["-MATERIAL"] = "SAE 1020"
    part = SimpleNamespace(ReferenceProduct=reference, UserRefProperties=_FakeProps(), Parameters=_FakeProps())
    created = module.create_missing_user_parameters(part, ["-MATERIAL", "-RUGOSIDADE", "-TRAT. TERMICO"])
    assert created == ["-RUGOSIDADE", "-TRAT. TERMICO"]
    assert set(reference.UserRefProperties.values) == {"-MATERIAL", "-RUGOSIDADE", "-TRAT. TERMICO"}
    assert part.UserRefProperties.values == {}


def test_create_missing_parameters_has_no_save_or_close():
    import inspect
    import engetak3d_parameters as module
    source = inspect.getsource(module.Engetak3DParametersApp._create_missing_parameters)
    for forbidden in ("StartCommand", ".Save(", ".Close(", "ActiveDocument"):
        assert forbidden not in source


@pytest.mark.parametrize("name,prefix", [
    ("26903646_M-040S10015WW-040D10015WW-ASS-A00-XBP.CATProduct", "26903646"),
    ("ab12_M-040S10015WW-040D10015WW-ASS-A00-XBP.CATProduct", "AB12"),
    ("OUTRO_M-qualquer.CATProduct", "OUTRO"),
    ("281-ABC.CATProduct", "281"),
])
def test_header_prefix(name, prefix):
    import engetak3d_parameters as module
    assert module.derive_prefix(name) == prefix
