#!/usr/bin/env python3
"""Generate CI JWT keys and bcrypt hash; append masked values to GITHUB_ENV."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

import bcrypt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def main() -> None:
    demo = os.environ["DEMO_PASSWORD"]
    for name, value in (
        ("POSTGRES_PASSWORD", os.environ["POSTGRES_PASSWORD"]),
        ("RABBITMQ_PASSWORD", os.environ["RABBITMQ_PASSWORD"]),
        ("DEMO_PASSWORD", demo),
    ):
        print(f"::add-mask::{value}")
        gh_env = os.environ.get("GITHUB_ENV")
        if gh_env:
            with open(gh_env, "a", encoding="utf-8") as fh:
                fh.write(f"{name}={value}\n")

    keys = Path("keys")
    keys.mkdir(parents=True, exist_ok=True)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    keys.joinpath("jwt_private.pem").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    keys.joinpath("jwt_public.pem").write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    digest = bcrypt.hashpw(demo.encode(), bcrypt.gensalt()).decode()
    print(f"::add-mask::{digest}")
    keys.joinpath(".ci_auth_hash").write_text(digest, encoding="utf-8")
    gh_env = os.environ.get("GITHUB_ENV")
    if gh_env:
        delim = secrets.token_hex(16)
        with open(gh_env, "a", encoding="utf-8") as fh:
            fh.write(f"AUTH_DEMO_PASSWORD_HASH<<{delim}\n{digest}\n{delim}\n")

    if not bcrypt.checkpw(demo.encode(), digest.encode()):
        raise SystemExit("DEMO_PASSWORD does not match auth hash")


if __name__ == "__main__":
    main()