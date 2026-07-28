from importlib import import_module
from pathlib import Path


def test_standard_agent_packages_are_importable() -> None:
    package_names = (
        "personal_agent.app",
        "personal_agent.agent",
        "personal_agent.domain",
        "personal_agent.evaluation",
        "personal_agent.infrastructure",
        "personal_agent.integrations",
        "personal_agent.knowledge",
        "personal_agent.tools",
    )

    for package_name in package_names:
        assert import_module(package_name) is not None


def test_packages_do_not_have_same_name_legacy_modules() -> None:
    source = Path(__file__).resolve().parents[2] / "src" / "personal_agent"

    assert (source / "app").is_dir()
    assert not (source / "app.py").exists()
    assert (source / "knowledge").is_dir()
    assert not (source / "knowledge.py").exists()


def test_removed_legacy_agent_paths_do_not_return() -> None:
    source = Path(__file__).resolve().parents[2] / "src" / "personal_agent"
    removed_paths = (
        source / "services.py",
        source / "capabilities",
        source / "agent/control",
        source / "agent/graph/graph.py",
        source / "agent/graph/progressive.py",
        source / "agent/prompts/conversation.py",
        source / "agent/prompts/knowledge_qa.py",
        source / "agent/prompts/routing.py",
    )

    assert [path.relative_to(source).as_posix() for path in removed_paths if path.exists()] == []
