"""Where a vault's index lives, and which vault a command works on"""
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from .config import Config, ConfigError

logger = logging.getLogger(__name__)


def model_storage_dir(storage_dir: Path, model: str) -> Path:
    """Where a model's index lives: the fallback default model directly in
    storage_dir (the original layout), every other model in storage_dir/<model>/."""
    from .engine.models import ModelRegistry
    if model == ModelRegistry.FALLBACK_DEFAULT_MODEL:
        return Path(storage_dir)
    return Path(storage_dir) / model


def detect_model(storage_dir: Path, fallback: str) -> str:
    """The model a folder's index was built with: fallback if it has an index
    for fallback, else the only model it has one for, else fallback."""
    from .engine.models import ModelRegistry
    storage_dir = Path(storage_dir)
    if (model_storage_dir(storage_dir, fallback) / "index.json").exists():
        return fallback
    found = [m for m in ModelRegistry.list_models()
             if (model_storage_dir(storage_dir, m) / "index.json").exists()]
    return found[0] if len(found) == 1 else fallback


@dataclass
class VaultTarget:
    """The vault a command works on: the configured one, or a folder given with --vault."""
    path: Path
    storage_dir: Path
    name: str
    model: str
    is_configured: bool


def resolve_vault(config: Config, path: Optional[str] = None) -> VaultTarget:
    """The configured vault, or (with path) any folder of notes.

    Another folder keeps its index in <folder>/.temoa/ and uses the model that
    index was built with (default_model when it has none yet).

    Raises:
        ConfigError: if path is not a directory
    """
    if path is not None:
        folder = Path(path).expanduser().resolve()
        if not folder.is_dir():
            raise ConfigError(f"not a directory: {path}")
        if folder != config.vault_path.resolve():
            storage_dir = folder / ".temoa"
            return VaultTarget(path=folder, storage_dir=storage_dir, name=folder.name,
                               model=detect_model(storage_dir, config.default_model),
                               is_configured=False)
    return VaultTarget(path=config.vault_path, storage_dir=config.storage_dir,
                       name=config.vault_name, model=config.default_model, is_configured=True)


def validate_storage_safe(
    storage_dir: Path,
    vault_path: Path,
    operation: str,
    force: bool = False,
    model: Optional[str] = None
) -> None:
    """
    Validate that storage directory is safe for operation on vault.

    Checks if storage_dir already contains an index for a different vault.
    If mismatch detected and force=False, raises ConfigError with solutions.

    Args:
        storage_dir: Storage directory to validate
        vault_path: Vault being operated on
        operation: Operation name (for error messages)
        force: If True, skip validation (dangerous!)
        model: Model name used for indexing; when provided, looks for the
               index in that model's directory (see model_storage_dir)

    Raises:
        ConfigError: If vault mismatch detected and force=False
    """
    if force:
        logger.warning(f"⚠️  Force mode: Skipping vault validation for {operation}")
        return

    index_file = (model_storage_dir(storage_dir, model) if model else Path(storage_dir)) / "index.json"

    if not index_file.exists():
        # No index yet - safe to proceed
        return

    # Read existing index metadata
    try:
        with open(index_file) as f:
            index_data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.warning(f"Could not read index metadata: {e}")
        # Can't validate - let it proceed (might be corrupted index)
        return

    # Check for vault_path in metadata
    if "vault_path" not in index_data:
        # Old index without metadata - auto-migrate
        logger.info("Migrating old index format (adding vault metadata)...")
        _add_vault_metadata(index_file, index_data, vault_path)
        return

    # Compare stored vault with current vault
    stored_vault = Path(index_data["vault_path"]).resolve()
    current_vault = vault_path.resolve()

    if stored_vault != current_vault:
        # MISMATCH DETECTED - block operation
        raise ConfigError(
            f"""
Storage directory mismatch detected!

Operation: {operation}
Target vault: {current_vault}
Existing index vault: {stored_vault}
Storage dir: {storage_dir}

This would overwrite the index for a different vault, causing data loss.

Solutions:
  1. Use correct vault path:
     temoa {operation} --vault {stored_vault}

  2. Delete existing index (if you're sure):
     rm -rf {storage_dir}

  3. Force overwrite (DANGER - will lose existing index):
     temoa {operation} --vault {current_vault} --force

Explanation:
  The storage directory contains an index for '{stored_vault}',
  but you're trying to index '{current_vault}'. This would
  overwrite the existing index with data from a different vault.
            """.strip()
        )


def _add_vault_metadata(
    index_file: Path,
    index_data: Dict[str, Any],
    vault_path: Path
) -> None:
    """
    Add vault metadata to an old index (migration).

    Updates index.json with vault_path, vault_name, and migrated_at.

    Args:
        index_file: Path to index.json
        index_data: Current index data (will be modified)
        vault_path: Vault this index belongs to
    """
    # Add metadata
    index_data["vault_path"] = str(vault_path.resolve())
    index_data["vault_name"] = vault_path.name
    index_data["migrated_at"] = datetime.now().isoformat()

    # Write back
    try:
        with open(index_file, "w") as f:
            json.dump(index_data, f, indent=2)
        logger.info(f"✓ Migrated index metadata for vault: {vault_path.name}")
    except IOError as e:
        logger.warning(f"Could not update index metadata: {e}")
        # Non-fatal - continue anyway
