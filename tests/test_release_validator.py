from __future__ import annotations

from pathlib import Path

from scripts.release_validator import ReleaseValidator


def test_zip_path_traversal_is_rejected(tmp_path: Path):
    import zipfile
    archive = tmp_path / "malicious.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("../outside.txt", "bad")
    assert ReleaseValidator(tmp_path).validate_zip(archive) is False
