import hashlib

from scripts.atlas_backup import sha256_file, verify_file


def test_backup_checksum_verifies_file(tmp_path):
    backup_file = tmp_path / "collection.jsonl.gz"
    backup_file.write_bytes(b"atlas-backup-content")
    expected = hashlib.sha256(b"atlas-backup-content").hexdigest()

    assert sha256_file(backup_file) == expected
    assert verify_file(backup_file, expected) is True
    assert verify_file(backup_file, "0" * 64) is False
