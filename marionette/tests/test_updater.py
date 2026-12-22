import io
import tarfile
from unittest.mock import Mock

import pytest

from marionette import updater


@pytest.fixture
def formats(tmp_path, monkeypatch):
    root = tmp_path / "formats"
    root.mkdir()
    monkeypatch.setattr(updater.marionette.dsl, "get_format_dir", lambda: root)
    return root


def package(tmp_path, extra=None):
    path = tmp_path / "package.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        directory = tarfile.TarInfo("./nested/")
        directory.type = tarfile.DIRTYPE
        archive.addfile(directory)
        member = tarfile.TarInfo("./nested/demo.mar")
        member.size = 4
        archive.addfile(member, io.BytesIO(b"demo"))
        if extra is not None:
            archive.addfile(extra)
    return path


def test_install_nested_format(tmp_path, formats):
    callback = Mock()
    worker = updater.FormatUpdater("unused", callback=callback)
    assert not worker.package_exists("20150701")
    worker.extract_package(("20150701", package(tmp_path)))
    assert worker.package_exists("20150701")
    assert (formats / "20150701/nested/demo.mar").read_bytes() == b"demo"
    callback.assert_called_once_with()


@pytest.mark.parametrize("name", ["", ".", "..", "a/b", r"a\b", "/root", "C:version"])
def test_invalid_manifest_name(name, formats, monkeypatch):
    download = Mock()
    monkeypatch.setattr(updater.threads, "deferToThread", download)
    worker = updater.FormatUpdater("unused")
    with pytest.raises(ValueError):
        worker.package_exists(name)
    with pytest.raises(ValueError):
        worker.install_package(name)
    with pytest.raises(ValueError):
        worker.extract_package((name, "unused"))
    download.assert_not_called()
    assert not list(formats.iterdir())


@pytest.mark.parametrize("name, kind", [
    ("../other.mar", tarfile.REGTYPE),
    ("/absolute.mar", tarfile.REGTYPE),
    (r"nested\other.mar", tarfile.REGTYPE),
    ("link", tarfile.SYMTYPE),
    ("hardlink", tarfile.LNKTYPE),
    ("pipe", tarfile.FIFOTYPE),
])
def test_invalid_member_discards_entire_update(tmp_path, formats, name, kind):
    member = tarfile.TarInfo(name)
    member.type = kind
    if member.issym() or member.islnk():
        member.linkname = "nested/demo.mar"
    callback = Mock()
    worker = updater.FormatUpdater("unused", callback=callback)
    with pytest.raises(ValueError):
        worker.extract_package(("20150702", package(tmp_path, member)))
    callback.assert_not_called()
    assert not list(formats.iterdir())


def test_staged_files_hidden_from_format_discovery(tmp_path, formats, monkeypatch):
    unpack = updater._unpack_formats

    def check_staging(archive, directory):
        unpack(archive, directory)
        assert updater.marionette.dsl.list_mar_files("client") == []

    monkeypatch.setattr(updater, "_unpack_formats", check_staging)
    updater.FormatUpdater("unused").extract_package(("20150701", package(tmp_path)))
    assert updater.marionette.dsl.list_mar_files("client") == ["nested/demo:20150701"]


def test_preserve_existing_package(tmp_path, formats):
    existing = formats / "20150701"
    existing.mkdir()
    worker = updater.FormatUpdater("unused")
    with pytest.raises(FileExistsError):
        worker.extract_package(("20150701", package(tmp_path)))
    assert not list(existing.iterdir())
