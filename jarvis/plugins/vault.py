"""
J.A.R.V.I.S. — Encrypted Secret Vault
Stores passwords and secrets in an AES-encrypted local file.

Security:
  - Key derivation: PBKDF2HMAC (SHA-256, 600,000 iterations) — NIST recommended
  - Encryption: Fernet (AES-128-CBC + HMAC-SHA256)
  - Random 16-byte salt stored with vault
  - Vault data never written to disk unencrypted

Requires: pip install cryptography

Vault file: data/vault.enc (inside the Jarvis project folder)

Usage:
  Jarvis, unlock my vault  → vault_unlock(master_password)
  Jarvis, add a secret     → vault_add(name, value)
  Jarvis, get my password  → vault_get(name)
  Jarvis, list my secrets  → vault_list()
  Jarvis, lock the vault   → vault_lock()
"""

import base64
import json
import os
import threading
from typing import Optional

# ── Vault file path ───────────────────────────────────────────────────────────
_VAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "vault.enc",
)

# ── In-memory state (cleared on lock) ────────────────────────────────────────
_unlocked_data: Optional[dict] = None
_vault_key:     Optional[tuple] = None   # (password_str, salt_bytes)
_lock = threading.Lock()


# ── Cryptography helpers ──────────────────────────────────────────────────────

def _make_fernet(password: str, salt: bytes):
    """Derive a Fernet cipher from password + salt using PBKDF2."""
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    from cryptography.fernet import Fernet

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=600_000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))
    return Fernet(key)


def _check_cryptography() -> Optional[str]:
    """Return an error message if cryptography is not installed, else None."""
    try:
        import cryptography  # noqa
        return None
    except ImportError:
        return "Vault requires the cryptography package. Run: pip install cryptography"


class Vault:

    @staticmethod
    def unlock(master_password: str) -> str:
        """Unlock the vault with the master password. Creates a new vault if none exists."""
        global _unlocked_data, _vault_key

        err = _check_cryptography()
        if err:
            return err

        if not master_password or not master_password.strip():
            return "A master password is required to unlock the vault, sir."

        os.makedirs(os.path.dirname(_VAULT_PATH), exist_ok=True)

        with _lock:
            if os.path.exists(_VAULT_PATH):
                # ── Open existing vault ───────────────────────────────────────
                try:
                    with open(_VAULT_PATH, "rb") as f:
                        raw = f.read()

                    if len(raw) < 16:
                        return "Vault file appears corrupted, sir."

                    salt      = raw[:16]
                    encrypted = raw[16:]
                    fernet    = _make_fernet(master_password, salt)

                    from cryptography.fernet import InvalidToken
                    try:
                        data = json.loads(fernet.decrypt(encrypted).decode("utf-8"))
                    except InvalidToken:
                        return "Incorrect master password, sir. Access denied."

                    _unlocked_data = data
                    _vault_key     = (master_password, salt)
                    count = len(data)
                    return (
                        f"Vault unlocked, sir. "
                        f"You have {count} secret{'s' if count != 1 else ''} stored."
                    )

                except Exception as e:
                    return f"Vault error: {e}"
            else:
                # ── Create new vault ──────────────────────────────────────────
                import secrets as _secrets
                salt           = _secrets.token_bytes(16)
                _unlocked_data = {}
                _vault_key     = (master_password, salt)
                Vault._persist()
                return (
                    "New vault created and unlocked, sir. "
                    "You can now add secrets with vault_add."
                )

    @staticmethod
    def _persist() -> None:
        """Write encrypted vault to disk. Must be called with _lock held or from safe context."""
        if _unlocked_data is None or _vault_key is None:
            return
        password, salt = _vault_key
        fernet    = _make_fernet(password, salt)
        encrypted = fernet.encrypt(json.dumps(_unlocked_data).encode("utf-8"))
        os.makedirs(os.path.dirname(_VAULT_PATH), exist_ok=True)
        with open(_VAULT_PATH, "wb") as f:
            f.write(salt + encrypted)

    @staticmethod
    def add_secret(name: str, value: str) -> str:
        """Store or update a named secret in the vault."""
        if _unlocked_data is None:
            return "Vault is locked, sir. Please unlock it first with your master password."
        if not name or not name.strip():
            return "Please provide a name for the secret, sir."
        with _lock:
            _unlocked_data[name.lower().strip()] = value
            Vault._persist()
        return f"Secret '{name}' saved to vault, sir."

    @staticmethod
    def get_secret(name: str) -> str:
        """Retrieve a named secret from the vault."""
        if _unlocked_data is None:
            return "Vault is locked, sir. Please unlock it first."
        key = name.lower().strip()
        val = _unlocked_data.get(key)
        if val is not None:
            return f"{name}: {val}"
        # Fuzzy search — find keys that contain the search term
        matches = [k for k in _unlocked_data if key in k or k in key]
        if matches:
            found = matches[0]
            return f"Found '{found}': {_unlocked_data[found]}"
        return f"No secret named '{name}' found in vault, sir."

    @staticmethod
    def list_secrets() -> str:
        """List the names of all stored secrets (values are never shown)."""
        if _unlocked_data is None:
            return "Vault is locked, sir. Please unlock it first."
        if not _unlocked_data:
            return "The vault is empty, sir. Use vault_add to store secrets."
        names = sorted(_unlocked_data.keys())
        return f"Vault contains {len(names)} secret(s): {', '.join(names)}"

    @staticmethod
    def delete_secret(name: str) -> str:
        """Remove a secret from the vault permanently."""
        if _unlocked_data is None:
            return "Vault is locked, sir."
        key = name.lower().strip()
        with _lock:
            if key in _unlocked_data:
                del _unlocked_data[key]
                Vault._persist()
                return f"Secret '{name}' permanently deleted from vault, sir."
            # Fuzzy delete
            matches = [k for k in _unlocked_data if key in k]
            if matches:
                found = matches[0]
                del _unlocked_data[found]
                Vault._persist()
                return f"Secret '{found}' deleted from vault, sir."
        return f"No secret named '{name}' found, sir."

    @staticmethod
    def lock() -> str:
        """Clear vault from memory (does not delete the file)."""
        global _unlocked_data, _vault_key
        with _lock:
            _unlocked_data = None
            _vault_key     = None
        return "Vault locked and cleared from memory, sir."

    @staticmethod
    def is_locked() -> bool:
        return _unlocked_data is None
