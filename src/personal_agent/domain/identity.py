"""Configurable identity represented by a Personal Agent instance."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AgentIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    display_name: str = Field(min_length=1, max_length=80)
    real_name: str | None = Field(default=None, min_length=1, max_length=80)
    aliases: tuple[str, ...] = Field(default_factory=tuple, max_length=20)
    description: str = Field(default="个人 Agent", min_length=1, max_length=120)

    @field_validator("display_name", "real_name", "description")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("aliases")
    @classmethod
    def normalize_aliases(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(value.strip() for value in values if value.strip()))

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                name for name in (self.display_name, self.real_name, *self.aliases) if name
            )
        )

    @classmethod
    def from_file(cls, path: Path) -> AgentIdentity:
        return cls.model_validate(json.loads(path.read_text(encoding="utf-8")))


DEFAULT_AGENT_IDENTITY = AgentIdentity(
    display_name="半岛",
    real_name="汤鹏",
    aliases=("汤老师",),
)

__all__ = ["DEFAULT_AGENT_IDENTITY", "AgentIdentity"]
