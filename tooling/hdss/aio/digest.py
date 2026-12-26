from __future__ import annotations

import hashlib


def member_digest(data: bytes) -> str:
    digest_hex = hashlib.sha256(data).hexdigest()
    return f"sha256:{digest_hex}"


def digest_hex(digest: str) -> str:
    if digest.startswith("sha256:"):
        return digest[7:]
    return digest


def root_digest(member_digests: list[str]) -> str:
    joined = "\n".join(digest_hex(d) for d in member_digests)
    root_hex = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return f"sha256:{root_hex}"
