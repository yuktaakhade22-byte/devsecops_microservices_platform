#!/usr/bin/env python3
"""Generate RSA JWT keys and a local .env file (both gitignored)."""

from __future__ import annotations

import getpass
import os
from pathlib import Path

import bcrypt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


ROOT = Path(__file__).resolve().parents[1]
KEYS_DIR = ROOT / "keys"
ENV_PATH = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"


def main() -> None:
    KEYS_DIR.mkdir(parents=True, exist_ok=True)
    private_path = KEYS_DIR / "jwt_private.pem"
    public_path = KEYS_DIR / "jwt_public.pem"

    if private_path.exists() or public_path.exists():
        overwrite = input("Keys already exist. Overwrite? [y/N]: ").strip().lower()
        if overwrite != "y":
            print("Skipped key generation.")
        else:
            _write_keys(private_path, public_path)
    else:
        _write_keys(private_path, public_path)

    demo_password = os.environ.get("DEMO_PASSWORD")
    if not demo_password:
        demo_password = getpass.getpass("Demo user password (default: demo): ") or "demo"

    password_hash = bcrypt.hashpw(demo_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    template = ENV_EXAMPLE.read_text(encoding="utf-8")
    lines = []
    for line in template.splitlines():
        if line.startswith("AUTH_DEMO_PASSWORD_HASH="):
            lines.append(f"AUTH_DEMO_PASSWORD_HASH={password_hash}")
        elif line.startswith("JWT_PRIVATE_KEY_PATH="):
            lines.append("JWT_PRIVATE_KEY_PATH=keys/jwt_private.pem")
        elif line.startswith("JWT_PUBLIC_KEY_PATH="):
            lines.append("JWT_PUBLIC_KEY_PATH=keys/jwt_public.pem")
        else:
            lines.append(line)
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {ENV_PATH}")
    print(f"Wrote {private_path} and {public_path}")


def _write_keys(private_path: Path, public_path: Path) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    private_path.write_bytes(private_pem)
    public_path.write_bytes(public_pem)
    try:
        private_path.chmod(0o600)
    except OSError:
        pass


if __name__ == "__main__":
    main()