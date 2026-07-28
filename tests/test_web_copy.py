from pathlib import Path


def test_frontend_uses_direct_personal_conversation_voice() -> None:
    web_dir = Path(__file__).resolve().parents[1] / "web"
    app_script = (web_dir / "app.js").read_text(encoding="utf-8")
    index = (web_dir / "index.html").read_text(encoding="utf-8")

    for stale_copy in (
        "半岛最近在研究什么",
        "介绍一下他做过的",
        "他为什么在做个人 Agent",
        "半岛有哪些工作经历",
    ):
        assert stale_copy not in app_script

    for current_copy in (
        "最近在忙什么",
        "这个 Agent 是怎么搭的",
        "讲讲阶梯计费项目",
        "你为什么离开字节",
        "你和别人怎么合作",
    ):
        assert current_copy in app_script

    assert "性格与生活" in index
    assert "不知道的就不瞎猜" in index
    assert "现有资料能告诉你什么" in index
    assert "现在能做什么" in index
    assert "查找并引用公开资料" in index
    assert "创建 Bandao AI 账号" in index


def test_frontend_assets_are_relative_to_the_mount_path() -> None:
    index = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(encoding="utf-8")

    assert 'href="styles.css"' in index
    assert 'src="app.js"' in index
    assert 'class="brand" href="./"' in index
    assert 'href="/styles.css"' not in index
    assert 'src="/app.js"' not in index


def test_streaming_answer_does_not_force_scroll_position() -> None:
    app_script = (Path(__file__).resolve().parents[1] / "web" / "app.js").read_text(
        encoding="utf-8"
    )
    request_agent = app_script.split("async function requestAgent", 1)[1].split(
        "function submitMessage", 1
    )[0]

    assert "scrollToBottom" not in request_agent
