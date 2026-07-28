"""Allowlisted synchronization of Bandao AI's public catalog facts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from personal_agent.knowledge.governance import assert_public_text_safe

PUBLIC_ORIGIN = "https://www.bandao-ai.com"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class BandaoPublicModel:
    name: str
    groups: tuple[str, ...]
    endpoint_types: tuple[str, ...]


@dataclass(frozen=True)
class BandaoPublicSnapshot:
    synced_at: datetime
    system_name: str
    system_version: str
    server_address: str
    registration_enabled: bool
    password_login_enabled: bool
    pricing_version: str
    models: tuple[BandaoPublicModel, ...]

    @classmethod
    def from_payloads(
        cls,
        status_payload: dict[str, Any],
        pricing_payload: dict[str, Any],
        *,
        synced_at: datetime,
    ) -> BandaoPublicSnapshot:
        status_data = status_payload.get("data")
        if status_payload.get("success") is not True or not isinstance(status_data, dict):
            raise ValueError("Bandao public status response is invalid")

        pricing_data = pricing_payload.get("data")
        if pricing_payload.get("success") is not True or not isinstance(pricing_data, list):
            raise ValueError("Bandao public pricing response is invalid")

        models: list[BandaoPublicModel] = []
        for item in pricing_data:
            if not isinstance(item, dict):
                continue
            name = _public_label(item.get("model_name"), max_length=160)
            if not name:
                continue
            models.append(
                BandaoPublicModel(
                    name=name,
                    groups=_public_text_list(item.get("enable_groups")),
                    endpoint_types=_public_text_list(item.get("supported_endpoint_types")),
                )
            )

        aware_synced_at = synced_at if synced_at.tzinfo else synced_at.replace(tzinfo=UTC)
        return cls(
            synced_at=aware_synced_at.astimezone(UTC),
            system_name=_public_label(status_data.get("system_name"), max_length=120),
            system_version=_public_label(status_data.get("version"), max_length=120),
            server_address=_public_https_url(status_data.get("server_address")),
            registration_enabled=status_data.get("register_enabled") is True,
            password_login_enabled=status_data.get("password_login_enabled") is True,
            pricing_version=_public_label(pricing_payload.get("pricing_version"), max_length=160),
            models=tuple(sorted(models, key=lambda model: model.name.casefold())),
        )


class BandaoPublicClient:
    """Read only the two public endpoints approved for materialization."""

    def __init__(self, *, timeout_seconds: float = 15.0) -> None:
        self.timeout_seconds = timeout_seconds

    def fetch_snapshot(self, *, synced_at: datetime | None = None) -> BandaoPublicSnapshot:
        with httpx.Client(
            base_url=PUBLIC_ORIGIN,
            timeout=self.timeout_seconds,
            follow_redirects=False,
            headers={"Accept": "application/json"},
        ) as client:
            status = _get_public_json(client, "/api/status")
            pricing = _get_public_json(client, "/api/pricing")
        return BandaoPublicSnapshot.from_payloads(
            status,
            pricing,
            synced_at=synced_at or datetime.now(UTC),
        )


def render_live_catalog_markdown(snapshot: BandaoPublicSnapshot) -> str:
    synced_at = snapshot.synced_at.astimezone(UTC).isoformat(timespec="seconds")
    synced_at = synced_at.replace("+00:00", "Z")
    registration = "开放" if snapshot.registration_enabled else "关闭"
    password_login = "开放" if snapshot.password_login_enabled else "关闭"
    lines = [
        "# Bandao AI 在线目录快照",
        "",
        "## 快照说明",
        "",
        (
            f"我在 {synced_at} 读取 Bandao AI 的公开状态和定价目录接口。"
            "这份快照只保留站点标识、注册状态、模型名称、可用分组和接口类型；"
            "不保存价格倍率、渠道、账号、调用记录或凭据。"
        ),
        "",
        (
            "模型和分组会变化。询问当前可用模型时，应同时说明这份快照的同步时间；"
            "精确价格以 https://www.bandao-ai.com/pricing 当前页面为准。"
        ),
        "",
        "## 站点状态",
        "",
        f"- 系统名称：{_markdown(snapshot.system_name or '未返回')}。",
        f"- 系统版本标识：{_markdown(snapshot.system_version or '未返回')}。",
        f"- 站点地址：{_markdown(snapshot.server_address or PUBLIC_ORIGIN)}。",
        f"- 账号注册：{registration}。",
        f"- 密码登录：{password_login}。",
        f"- 定价目录版本：{_markdown(snapshot.pricing_version or '未返回')}。",
        f"- 当前目录包含 {len(snapshot.models)} 个模型条目。",
        "",
        "## 当前模型、分组与接口类型",
        "",
        "| 模型 | 可用分组 | 接口类型 |",
        "| --- | --- | --- |",
    ]
    lines.extend(
        "| {name} | {groups} | {endpoints} |".format(
            name=_markdown(model.name),
            groups=_markdown("、".join(model.groups) or "未返回"),
            endpoints=_markdown("、".join(model.endpoint_types) or "未返回"),
        )
        for model in snapshot.models
    )
    markdown = "\n".join(lines).rstrip() + "\n"
    assert_public_text_safe(markdown)
    return markdown


def write_live_catalog(snapshot: BandaoPublicSnapshot, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(f"{output_path.suffix}.tmp")
    temporary_path.write_text(render_live_catalog_markdown(snapshot), encoding="utf-8")
    temporary_path.replace(output_path)


def _get_public_json(client: httpx.Client, path: str) -> dict[str, Any]:
    response = client.get(path)
    response.raise_for_status()
    if len(response.content) > MAX_RESPONSE_BYTES:
        raise ValueError(f"Bandao public response is too large: {path}")
    payload = response.json()
    if not isinstance(payload, dict):
        raise TypeError(f"Bandao public response is not an object: {path}")
    return payload


def _public_text(value: Any, *, max_length: int = 120) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:max_length]


def _public_text_list(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    items = (_public_label(item, max_length=120) for item in value)
    return tuple(dict.fromkeys(item for item in items if item))


def _public_https_url(value: Any) -> str:
    text = _public_text(value, max_length=300)
    parsed = urlparse(text)
    expected_host = urlparse(PUBLIC_ORIGIN).hostname
    if (
        parsed.scheme != "https"
        or parsed.hostname != expected_host
        or parsed.username is not None
        or parsed.password is not None
    ):
        return ""
    return PUBLIC_ORIGIN


def _public_label(value: Any, *, max_length: int) -> str:
    text = _public_text(value, max_length=max_length)
    allowed_punctuation = " ._:+-/"
    if not text or not all(char.isalnum() or char in allowed_punctuation for char in text):
        return ""
    return text


def _markdown(value: str) -> str:
    return value.replace("|", "\\|").replace("`", "\\`")


__all__ = [
    "PUBLIC_ORIGIN",
    "BandaoPublicClient",
    "BandaoPublicModel",
    "BandaoPublicSnapshot",
    "render_live_catalog_markdown",
    "write_live_catalog",
]
