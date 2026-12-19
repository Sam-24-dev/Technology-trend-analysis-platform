import hashlib
import io
import stat
import zipfile

import pytest
from quality.weekly_artifact_integrity import CORE_UI_PATHS, verify_core_ui_archive


def archive_and_inventory(files, *, modes=None, extra=None):
    inventory = {
        name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        for name, data in files.items()
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as bundle:
        for name, data in list(files.items()) + (extra or []):
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = ((modes or {}).get(name, stat.S_IFREG | 0o644)) << 16
            bundle.writestr(item, data)
    return output.getvalue(), inventory


@pytest.fixture
def files():
    return {name: ("synthetic " + name).encode() for name in CORE_UI_PATHS}


def verify(data, inventory):
    verify_core_ui_archive(data, trusted_archive_sha256=hashlib.sha256(data).hexdigest(),
                           trusted_inventory=inventory)


def test_accepts_pinned_archive(files):
    data, inventory = archive_and_inventory(files)
    verify(data, inventory)


def test_rejects_changed_archive_digest(files):
    data, inventory = archive_and_inventory(files)
    with pytest.raises(ValueError, match="Archive digest mismatch"):
        verify_core_ui_archive(data, trusted_archive_sha256="0" * 64, trusted_inventory=inventory)


def test_rejects_non_bytes_archive(files):
    _, inventory = archive_and_inventory(files)
    with pytest.raises(TypeError, match="Archive must be bytes"):
        verify_core_ui_archive("not bytes", trusted_archive_sha256="0" * 64, trusted_inventory=inventory)


def test_rejects_nul_suffix_in_raw_local_and_central_names(files):
    _, inventory = archive_and_inventory(files)
    name = next(iter(files))
    renamed = dict(files)
    renamed[name + "-suffix"] = renamed.pop(name)
    data, _ = archive_and_inventory(renamed)
    original = (name + "-suffix").encode()
    corrupted = (name + "\x00suffix").encode()
    assert data.count(original) == 2
    with pytest.raises(ValueError, match="Invalid archive filename"):
        verify(data.replace(original, corrupted), inventory)


@pytest.mark.parametrize("change", ["missing", "extra", "duplicate", "symlink", "content"])
def test_rejects_corrupt_or_unexpected_members(files, change):
    _, trusted = archive_and_inventory(files)
    first = next(iter(files))
    modes, extra = None, None
    if change == "missing":
        files.pop(first)
    elif change == "extra":
        extra = [("../escape", b"x")]
    elif change == "duplicate":
        extra = [(first, files[first])]
    elif change == "symlink":
        modes = {first: stat.S_IFLNK | 0o777}
    else:
        files[first] = b"x" * len(files[first])
    data, _ = archive_and_inventory(files, modes=modes, extra=extra)
    with pytest.raises(ValueError):
        verify(data, trusted)
