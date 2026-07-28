"""Initialize a new Personal Agent identity and Markdown knowledge directory."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from personal_agent.domain.identity import AgentIdentity


def initialize_instance(
    target: Path,
    *,
    display_name: str,
    real_name: str | None = None,
    aliases: Sequence[str] = (),
) -> tuple[Path, ...]:
    identity = AgentIdentity(
        display_name=display_name,
        real_name=real_name,
        aliases=tuple(aliases),
    )
    target = target.expanduser().resolve()
    knowledge_dir = target / "knowledge"
    outputs = (
        target / "agent.json",
        knowledge_dir / "manifest.json",
        knowledge_dir / "profile.md",
    )
    existing = [path for path in outputs if path.exists()]
    if existing:
        names = ", ".join(str(path) for path in existing)
        raise FileExistsError(f"refusing to overwrite existing files: {names}")

    knowledge_dir.mkdir(parents=True, exist_ok=True)
    outputs[0].write_text(
        json.dumps(identity.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    outputs[1].write_text(
        json.dumps({"version": 1, "public": ["profile.md"]}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    outputs[2].write_text(
        f"# {identity.display_name}的个人资料\n\n## 基本信息\n\n在这里填写允许公开的资料。\n",
        encoding="utf-8",
    )
    return outputs


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--name", required=True, help="对外展示名称")
    parser.add_argument("--real-name", default=None, help="可选的真实姓名")
    parser.add_argument("--alias", action="append", default=[], help="可重复填写的称呼")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    outputs = initialize_instance(
        args.target,
        display_name=args.name,
        real_name=args.real_name,
        aliases=args.alias,
    )
    print("Initialized Personal Agent:")
    for path in outputs:
        print(f"- {path}")


if __name__ == "__main__":
    main()
