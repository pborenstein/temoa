"""Tests for storage utilities (multi-vault support)"""
import json
import pytest
from pathlib import Path
from temoa.storage import (
    detect_model,
    validate_storage_safe,
    model_storage_dir,
    resolve_vault,
)
from temoa.config import Config, ConfigError


class TestValidateStorageSafe:
    """Test storage validation (prevents vault mismatch)"""

    def test_no_index_is_safe(self, tmp_path):
        """No index.json means safe to proceed"""
        storage = tmp_path / "storage"
        storage.mkdir()
        vault = tmp_path / "vault"
        vault.mkdir()

        # Should not raise
        validate_storage_safe(storage, vault, "index", force=False)

    def test_matching_vault_is_safe(self, tmp_path):
        """Index for same vault is safe"""
        storage = tmp_path / "storage"
        storage.mkdir()
        vault = tmp_path / "vault"
        vault.mkdir()

        # Create index with matching vault
        model_dir = storage / "all-mpnet-base-v2"
        model_dir.mkdir(parents=True)
        index_file = model_dir / "index.json"
        index_file.write_text(json.dumps({
            "vault_path": str(vault.resolve()),
            "vault_name": vault.name
        }))

        # Should not raise
        validate_storage_safe(storage, vault, "index", force=False, model="all-mpnet-base-v2")

    def test_mismatched_vault_raises_error(self, tmp_path):
        """Index for different vault raises ConfigError"""
        storage = tmp_path / "storage"
        storage.mkdir()
        vault1 = tmp_path / "vault1"
        vault2 = tmp_path / "vault2"
        vault1.mkdir()
        vault2.mkdir()

        # Create index for vault1
        model_dir = storage / "all-mpnet-base-v2"
        model_dir.mkdir(parents=True)
        index_file = model_dir / "index.json"
        index_file.write_text(json.dumps({
            "vault_path": str(vault1.resolve()),
            "vault_name": vault1.name
        }))

        # Try to validate for vault2 - should raise
        with pytest.raises(ConfigError) as exc_info:
            validate_storage_safe(storage, vault2, "index", force=False, model="all-mpnet-base-v2")

        assert "Storage directory mismatch" in str(exc_info.value)
        assert "vault1" in str(exc_info.value)
        assert "vault2" in str(exc_info.value)

    def test_force_skips_validation(self, tmp_path):
        """force=True skips validation"""
        storage = tmp_path / "storage"
        storage.mkdir()
        vault1 = tmp_path / "vault1"
        vault2 = tmp_path / "vault2"
        vault1.mkdir()
        vault2.mkdir()

        # Create index for vault1
        model_dir = storage / "all-mpnet-base-v2"
        model_dir.mkdir(parents=True)
        index_file = model_dir / "index.json"
        index_file.write_text(json.dumps({
            "vault_path": str(vault1.resolve()),
            "vault_name": vault1.name
        }))

        # With force=True, should not raise
        validate_storage_safe(storage, vault2, "index", force=True, model="all-mpnet-base-v2")

    def test_old_index_without_metadata_migrates(self, tmp_path):
        """Index without vault_path gets auto-migrated"""
        storage = tmp_path / "storage"
        storage.mkdir()
        vault = tmp_path / "vault"
        vault.mkdir()

        # Create old index without vault metadata
        model_dir = storage / "all-mpnet-base-v2"
        model_dir.mkdir(parents=True)
        index_file = model_dir / "index.json"
        index_file.write_text(json.dumps({
            "model_name": "all-mpnet-base-v2",
            "embedding_dim": 768
        }))

        # Should not raise, and should add metadata
        validate_storage_safe(storage, vault, "index", force=False, model="all-mpnet-base-v2")

        # Check metadata was added
        updated_data = json.loads(index_file.read_text())
        assert "vault_path" in updated_data
        assert updated_data["vault_path"] == str(vault.resolve())
        assert "vault_name" in updated_data
        assert updated_data["vault_name"] == vault.name
        assert "migrated_at" in updated_data

    def test_corrupted_index_does_not_crash(self, tmp_path):
        """Corrupted index.json doesn't crash validation"""
        storage = tmp_path / "storage"
        storage.mkdir()
        vault = tmp_path / "vault"
        vault.mkdir()

        # Create corrupted index
        model_dir = storage / "all-mpnet-base-v2"
        model_dir.mkdir(parents=True)
        index_file = model_dir / "index.json"
        index_file.write_text("{ invalid json }")

        # Should not raise (can't validate, so let it proceed)
        validate_storage_safe(storage, vault, "index", force=False, model="all-mpnet-base-v2")


class TestModelStorageDir:
    """The fallback default model lives in storage_dir; others in a subdirectory"""

    def test_fallback_default_model_in_base_dir(self, tmp_path):
        assert model_storage_dir(tmp_path, "all-MiniLM-L6-v2") == tmp_path

    def test_other_model_in_subdir(self, tmp_path):
        assert model_storage_dir(tmp_path, "all-mpnet-base-v2") == tmp_path / "all-mpnet-base-v2"

    def test_mismatch_detected_for_fallback_default_model(self, tmp_path):
        (tmp_path / "index.json").write_text(json.dumps({"vault_path": str(tmp_path / "other")}))
        vault = tmp_path / "vault"
        vault.mkdir()
        with pytest.raises(ConfigError):
            validate_storage_safe(tmp_path, vault, "index", model="all-MiniLM-L6-v2")


@pytest.fixture
def config(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({
        "vault_path": str(main),
        "index_path": str(tmp_path / "idx"),
        "default_model": "all-mpnet-base-v2",
        "vaults": [{"name": "legacy", "path": str(main)}],  # ignored since DEC-114
        "server": {"host": "0.0.0.0", "port": 8080},
        "search": {"default_limit": 10, "max_limit": 50, "timeout": 10},
    }))
    return Config(config_file)


class TestDetectModel:
    def test_prefers_fallback_when_indexed(self, tmp_path):
        (tmp_path / "all-mpnet-base-v2").mkdir()
        (tmp_path / "all-mpnet-base-v2" / "index.json").write_text("{}")
        (tmp_path / "index.json").write_text("{}")
        assert detect_model(tmp_path, "all-mpnet-base-v2") == "all-mpnet-base-v2"

    def test_the_only_indexed_model(self, tmp_path):
        (tmp_path / "index.json").write_text("{}")  # all-MiniLM-L6-v2 lives in the base dir
        assert detect_model(tmp_path, "all-mpnet-base-v2") == "all-MiniLM-L6-v2"

    def test_no_index_uses_fallback(self, tmp_path):
        assert detect_model(tmp_path, "all-mpnet-base-v2") == "all-mpnet-base-v2"


class TestResolveVault:
    """The configured vault, or any folder given with --vault"""

    def test_configured_vault(self, config, tmp_path):
        t = resolve_vault(config)
        assert t.is_configured
        assert t.name == "main"
        assert t.path == (tmp_path / "main").resolve()
        assert t.storage_dir == config.storage_dir
        assert t.model == "all-mpnet-base-v2"

    def test_configured_vault_by_path(self, config, tmp_path):
        assert resolve_vault(config, str(tmp_path / "main")).is_configured

    def test_other_folder(self, config, tmp_path):
        corpus = tmp_path / "corpus"
        (corpus / ".temoa").mkdir(parents=True)
        (corpus / ".temoa" / "index.json").write_text("{}")
        t = resolve_vault(config, str(corpus))
        assert not t.is_configured
        assert t.name == "corpus"
        assert t.storage_dir == corpus.resolve() / ".temoa"
        assert t.model == "all-MiniLM-L6-v2"  # what its index was built with

    def test_not_a_directory(self, config, tmp_path):
        with pytest.raises(ConfigError, match="not a directory"):
            resolve_vault(config, str(tmp_path / "nope"))
