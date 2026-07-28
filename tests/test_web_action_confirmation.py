from pathlib import Path


def _web_source() -> tuple[str, str, str]:
    web_dir = Path(__file__).resolve().parents[1] / "web"
    return (
        (web_dir / "index.html").read_text(encoding="utf-8"),
        (web_dir / "app.js").read_text(encoding="utf-8"),
        (web_dir / "styles.css").read_text(encoding="utf-8"),
    )


def test_pending_action_card_is_outside_the_conversation_log() -> None:
    index, script, styles = _web_source()

    assert 'id="actionRegion"' in index
    assert index.index('id="actionRegion"') < index.index('class="composer-region"')
    assert "const actionTickets = new WeakMap();" in script
    assert ".action-card" in styles


def test_action_credentials_are_kept_out_of_persisted_chat_state() -> None:
    _, script, _ = _web_source()

    state_block = script[
        script.index("const state = {") : script.index("function setConversationDate")
    ]
    persistence_block = script[
        script.index("function saveConversation") : script.index("function clearConversation")
    ]
    history_block = script[
        script.index("function historyPayload") : script.index("function insertBeforeSuggestions")
    ]

    for sensitive_name in (
        "confirmationToken",
        "confirmation_token",
        "password",
        "one_time_secret",
    ):
        assert sensitive_name not in state_block
        assert sensitive_name not in persistence_block
        assert sensitive_name not in history_block

    assert (
        "body: JSON.stringify({ confirmation_token: ticket.confirmationToken, password })" in script
    )
    assert 'input.value = "";\n    setActionBusy(card, true);' in script
    assert "renderSuccessfulAction(card, oneTimeSecret);" in script


def test_action_errors_use_fixed_copy_instead_of_response_details() -> None:
    _, script, _ = _web_source()

    action_error_block = script[
        script.index("function actionErrorMessage") : script.index(
            "async function submitActionConfirmation"
        )
    ]
    assert "操作已过期，请重新发起。" in action_error_block
    assert 'code === "registration_rejected"' in action_error_block
    assert "用户名可能已被使用" in action_error_block
    assert "远端结果无法确认，请先尝试登录，不要重复创建。" in action_error_block
    assert "await navigator.clipboard.writeText(input.value);" in script


def test_action_confirmation_never_retries_an_ambiguous_result() -> None:
    _, script, _ = _web_source()

    confirmation_block = script[
        script.index("async function submitActionConfirmation") : script.index(
            "async function cancelPendingAction"
        )
    ]
    assert confirmation_block.count("fetch(") == 1
    assert "确认结果没有返回，请先尝试登录，不要重复创建。" in confirmation_block
    assert "setActionBusy(card, false);" in confirmation_block
    assert "[422, 429].includes(error.status)" in confirmation_block
    assert "error.code = errorCode;" in confirmation_block


def test_successful_action_becomes_a_compact_explicitly_dismissible_result() -> None:
    _, script, styles = _web_source()

    success_block = script[
        script.index("function renderSuccessfulAction") : script.index(
            "async function copyOneTimeSecret"
        )
    ]
    dismiss_block = script[
        script.index("function dismissActionResult") : script.index(
            "function renderSuccessfulAction"
        )
    ]

    assert 'textContent = "账号已创建";' in success_block
    assert "form?.remove();" in success_block
    assert 'done.textContent = "完成";' in success_block
    assert 'done.addEventListener("click", () => dismissActionResult(card));' in success_block
    assert "wipeOneTimeSecrets(card);" in dismiss_block
    assert "card.replaceChildren();" in dismiss_block
    assert "elements.actionRegion.hidden = true;" in dismiss_block
    assert "state.actionBusy = false;" in dismiss_block
    assert "elements.messageInput.focus({ preventScroll: true });" in dismiss_block
    assert "state.actionBusy = true;" in success_block
    assert '.action-card[data-state="succeeded"]' in styles


def test_one_time_secret_is_wiped_from_response_and_dom() -> None:
    _, script, _ = _web_source()

    secret_block = script[
        script.index("function renderOneTimeSecret") : script.index("function dismissActionResult")
    ]

    assert 'secret.value = "";' in secret_block
    assert 'input.value = "";' in secret_block
    assert "wipeOneTimeSecrets(elements.actionRegion);" in script


def test_terminal_action_removes_the_stale_confirmation_form() -> None:
    _, script, styles = _web_source()

    terminal_block = script[
        script.index("function renderTerminalAction") : script.index(
            "async function copyOneTimeSecret"
        )
    ]

    assert 'heading.querySelector(".action-eyebrow").textContent = "操作结果";' in terminal_block
    assert "form?.remove();" in terminal_block
    assert 'close.textContent = "关闭";' in terminal_block
    assert "dismissActionResult(card)" in terminal_block
    assert ".action-result-footer.is-end-only" in styles
