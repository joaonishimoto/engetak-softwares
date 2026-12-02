from unittest.mock import Mock


def test_launcher_contains_only_3d_and_2d(monkeypatch):
    import app
    chooser = Mock()
    factory = Mock(return_value=chooser)
    monkeypatch.setattr(app, "get_profile", lambda: None)
    monkeypatch.setattr(app.licensing, "require_license", lambda parent: ({}, 7))
    monkeypatch.setattr(app, "SoftwareChooserApp", factory)
    app.main()
    options = factory.call_args.kwargs["options"]
    assert [option["factory"] for option in options] == [
        app.Engetak3DParametersApp, app.Engetak2DFormatsApp,
    ]
    chooser.mainloop.assert_called_once_with()
