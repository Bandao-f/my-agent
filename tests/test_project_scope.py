from pathlib import Path


def test_personal_agent_scope_has_no_regional_agent_residue() -> None:
    root = Path(__file__).resolve().parents[1]
    excluded_parts = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "tests"}
    text_suffixes = {
        ".css",
        ".dockerfile",
        ".html",
        ".js",
        ".json",
        ".md",
        ".py",
        ".toml",
        ".yml",
        ".yaml",
    }
    text_names = {"Dockerfile", ".dockerignore", ".env", ".env.example"}
    forbidden_terms = (
        "\u9f99\u5c97",
        "long" + "gang",
    )

    for path in root.rglob("*"):
        if not path.is_file() or any(part in excluded_parts for part in path.parts):
            continue
        if path.suffix.lower() not in text_suffixes and path.name not in text_names:
            continue
        content = path.read_text(encoding="utf-8").casefold()
        assert not any(term in content for term in forbidden_terms), path
