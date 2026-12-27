from marionette import dsl


def test_version_selection(tmp_path, monkeypatch):
    monkeypatch.setattr(dsl, "get_format_dir", lambda: tmp_path)
    old = tmp_path / "20240101" / "nested" / "demo.mar"
    new = tmp_path / "20250101" / "nested" / "demo.mar"
    for path in (new, old):
        path.parent.mkdir(parents=True)
        path.touch()
    (tmp_path / "20260101").mkdir()

    name = "nested/demo"
    assert dsl.find_mar_files("server", name) == [str(old), str(new)]
    assert dsl.find_mar_files("client", name) == [str(new)]
    assert dsl.find_mar_files("client", name, "20240101") == [str(old)]
    assert dsl.get_latest_version("client", name) == "20250101"
    assert dsl.find_mar_files("server", "missing") == []
    assert dsl.get_latest_version("client", "missing") is None
