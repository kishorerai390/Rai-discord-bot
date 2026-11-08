import hashlib

import pytest

from scripts.atlas_backup import (
    sha256_file,
    validate_restore_target,
    verify_backup_files,
    verify_file,
)


def test_backup_checksum_verifies_file(tmp_path):
    backup_file = tmp_path / "collection.jsonl.gz"
    backup_file.write_bytes(b"atlas-backup-content")
    expected = hashlib.sha256(b"atlas-backup-content").hexdigest()

    assert sha256_file(backup_file) == expected
    assert verify_file(backup_file, expected) is True
    assert verify_file(backup_file, "0" * 64) is False


def test_restore_allows_separate_test_database():
    assert validate_restore_target(
        "MusicMaid", "MusicMaid_restore_test", allow_source_database=False
    ) == "MusicMaid_restore_test"


def test_restore_refuses_source_database_by_default():
    with pytest.raises(ValueError, match="Refusing to restore"):
        validate_restore_target(
            "MusicMaid", "MusicMaid", allow_source_database=False
        )


def test_restore_requires_explicit_source_database_override():
    assert validate_restore_target(
        "MusicMaid", "MusicMaid", allow_source_database=True
    ) == "MusicMaid"


def test_restore_preflights_all_collection_checksums(tmp_path):
    good = tmp_path / "good.jsonl.gz"
    bad = tmp_path / "bad.jsonl.gz"
    good.write_bytes(b"good")
    bad.write_bytes(b"bad")
    manifest = {
        "collections": [
            {"file": "good.jsonl.gz", "sha256": hashlib.sha256(b"good").hexdigest()},
            {"file": "bad.jsonl.gz", "sha256": "0" * 64},
        ]
    }
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify_backup_files(tmp_path, manifest)
