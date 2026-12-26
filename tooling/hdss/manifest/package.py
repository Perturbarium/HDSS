from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MemberFile:
    path: Path
    rel_path: str
    subset: str
    data: bytes = field(repr=False)
    kind: str | None = None

    @property
    def text(self) -> str:
        return self.data.decode("utf-8")


@dataclass
class Package:
    root: Path
    members: list[MemberFile] = field(default_factory=list)
    ulm_files: list[MemberFile] = field(default_factory=list)
    uio_files: list[MemberFile] = field(default_factory=list)
    uim_files: list[MemberFile] = field(default_factory=list)
    presentation: MemberFile | None = None
    environment_schema: MemberFile | None = None

    def member_by_rel(self, rel_path: str) -> MemberFile | None:
        for member in self.members:
            if member.rel_path.replace("\\", "/") == rel_path.replace("\\", "/"):
                return member
        return None
