(() => {
  "use strict";

  const STORAGE_KEY = "bandao-personal-agent:conversation:v3";
  const MAX_HISTORY_MESSAGES = 24;
  const MAX_HISTORY_CHARACTERS = 12000;
  const MAX_INPUT_LENGTH = 2000;
  const ACTION_REQUEST_TIMEOUT = 30000;

  const recommendations = {
    auto: [
      "最近在忙什么？",
      "这个 Agent 是怎么搭的？",
      "讲讲阶梯计费项目",
    ],
    knowledge: [
      "你为什么离开字节？",
      "讲讲阶梯计费系统的重构过程",
      "你和别人怎么合作？",
    ],
    chat: ["你好，先认识一下", "聊聊 AI Agent 的设计思路", "陪我随便聊两句"],
  };

  const modeCopy = {
    auto: { caption: "由 Agent 判断", label: "自动" },
    knowledge: { caption: "公开资料", label: "个人资料" },
    chat: { caption: "日常对话", label: "闲聊" },
  };

  const elements = {
    healthStatus: document.querySelector("#healthStatus"),
    healthText: document.querySelector("#healthText"),
    knowledgeCount: document.querySelector("#knowledgeCount"),
    clearConversation: document.querySelector("#clearConversation"),
    modeCaption: document.querySelector("#modeCaption"),
    modeOptions: Array.from(document.querySelectorAll(".mode-option")),
    conversationLog: document.querySelector("#conversationLog"),
    conversationDate: document.querySelector("#conversationDate"),
    suggestions: document.querySelector("#suggestions"),
    actionRegion: document.querySelector("#actionRegion"),
    chatForm: document.querySelector("#chatForm"),
    messageInput: document.querySelector("#messageInput"),
    characterCount: document.querySelector("#characterCount"),
    sendButton: document.querySelector("#sendButton"),
    sessionNote: document.querySelector("#sessionNote"),
    assistantTemplate: document.querySelector("#assistantMessageTemplate"),
    userTemplate: document.querySelector("#userMessageTemplate"),
    typingTemplate: document.querySelector("#typingTemplate"),
    canvas: document.querySelector("#knowledgeCanvas"),
  };

  const state = {
    mode: "auto",
    messages: [],
    loading: false,
    actionBusy: false,
    typingNode: null,
    errorNode: null,
    lastFailedRequest: null,
    storageAvailable: true,
    orbit: null,
  };

  // Action tickets deliberately stay out of message state and browser storage.
  const actionTickets = new WeakMap();
  let activeActionCard = null;

  function setConversationDate() {
    try {
      elements.conversationDate.textContent = new Intl.DateTimeFormat("zh-CN", {
        month: "long",
        day: "numeric",
        weekday: "short",
      }).format(new Date());
    } catch (_error) {
      elements.conversationDate.textContent = "今天";
    }
  }

  function normalizeStoredMessage(message) {
    if (!message || !["user", "assistant"].includes(message.role)) return null;
    if (typeof message.content !== "string" || !message.content.trim()) return null;

    const normalized = {
      role: message.role,
      content: message.content.trim().slice(0, 12000),
    };

    if (message.role === "assistant" && message.meta && typeof message.meta === "object") {
      const sources = Array.isArray(message.meta.sources)
        ? message.meta.sources.filter(isValidSource).slice(0, 10)
        : [];
      normalized.meta = {
        mode: ["knowledge", "chat"].includes(message.meta.mode)
          ? message.meta.mode
          : "knowledge",
        grounded: Boolean(message.meta.grounded),
        sources,
        requestId:
          typeof message.meta.requestId === "string" ? message.meta.requestId.slice(0, 128) : "",
      };
    }

    return normalized;
  }

  function loadConversation() {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      const records = Array.isArray(parsed) ? parsed : parsed.messages;
      if (!Array.isArray(records)) return [];
      return records
        .map(normalizeStoredMessage)
        .filter(Boolean)
        .slice(-MAX_HISTORY_MESSAGES);
    } catch (_error) {
      state.storageAvailable = false;
      elements.sessionNote.textContent = "对话仅保留到页面关闭";
      return [];
    }
  }

  function saveConversation() {
    if (!state.storageAvailable) return;
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ version: 1, messages: state.messages.slice(-MAX_HISTORY_MESSAGES) }),
      );
    } catch (_error) {
      state.storageAvailable = false;
      elements.sessionNote.textContent = "对话仅保留到页面关闭";
    }
  }

  function clearConversation() {
    if (state.loading || state.actionBusy) return;

    state.messages = [];
    state.lastFailedRequest = null;
    clearPendingAction();
    removeError();
    elements.conversationLog
      .querySelectorAll("[data-conversation-message]")
      .forEach((node) => node.remove());

    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch (_error) {
      state.storageAvailable = false;
    }

    renderSuggestions();
    elements.messageInput.value = "";
    resizeTextarea();
    updateComposerState();
    elements.messageInput.focus({ preventScroll: true });
    scrollToBottom(false);
  }

  function isValidSource(source) {
    return (
      source &&
      typeof source === "object" &&
      typeof source.title === "string" &&
      typeof source.section === "string"
    );
  }

  function historyPayload(records) {
    const history = [];
    let characters = 0;
    for (const record of records.slice(-MAX_HISTORY_MESSAGES).reverse()) {
      const content = record.content.slice(0, 4000);
      if (characters + content.length > MAX_HISTORY_CHARACTERS) break;
      history.unshift({ role: record.role, content });
      characters += content.length;
    }
    return history;
  }

  function insertBeforeSuggestions(node) {
    node.dataset.conversationMessage = "true";
    elements.conversationLog.insertBefore(node, elements.suggestions);
  }

  function appendUserMessage(record) {
    const node = elements.userTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector(".message-content").textContent = record.content;
    insertBeforeSuggestions(node);
    return node;
  }

  function appendAssistantMessage(record) {
    const node = elements.assistantTemplate.content.firstElementChild.cloneNode(true);
    const metadata = record.meta || {
      mode: "knowledge",
      grounded: false,
      sources: [],
      requestId: "",
    };
    const sources = Array.isArray(metadata.sources) ? metadata.sources.filter(isValidSource) : [];

    node.querySelector(".message-content").textContent = record.content;
    renderMessageMetadata(node.querySelector(".message-meta"), metadata, sources);
    renderSources(node.querySelector(".message-sources"), sources);
    insertBeforeSuggestions(node);
    return node;
  }

  function beginStreamingAssistantMessage() {
    const node = elements.assistantTemplate.content.firstElementChild.cloneNode(true);
    node.querySelector(".message-content").textContent = "";
    node.querySelector(".message-meta").replaceChildren();
    node.querySelector(".message-sources").replaceChildren();
    insertBeforeSuggestions(node);
    return node;
  }

  function finishStreamingAssistantMessage(node, record) {
    const metadata = record.meta;
    const sources = Array.isArray(metadata.sources) ? metadata.sources.filter(isValidSource) : [];
    node.querySelector(".message-content").textContent = record.content;
    renderMessageMetadata(node.querySelector(".message-meta"), metadata, sources);
    renderSources(node.querySelector(".message-sources"), sources);
  }

  function renderMessageMetadata(container, metadata, sources) {
    container.replaceChildren();

    const mode = metadata.mode === "chat" ? "chat" : "knowledge";
    const modeElement = document.createElement("span");
    modeElement.className = "meta-mode";
    modeElement.textContent = mode === "chat" ? "闲聊" : "个人资料";
    container.append(modeElement);

    const grounding = document.createElement("span");
    if (sources.length) {
      grounding.textContent = `参考 ${sources.length} 条公开资料`;
    } else if (metadata.grounded) {
      grounding.textContent = "依据公开资料";
    } else if (mode === "knowledge") {
      grounding.textContent = "公开资料中暂无相关记录";
      grounding.className = "meta-missing";
    } else {
      grounding.textContent = "未引用个人资料";
    }
    container.append(grounding);

    if (metadata.requestId) {
      const request = document.createElement("span");
      request.textContent = `请求 ${metadata.requestId.slice(0, 8)}`;
      request.title = `Request ID: ${metadata.requestId}`;
      container.append(request);
    }
  }

  function renderSources(container, sources) {
    container.replaceChildren();
    if (!sources.length) return;

    const disclosure = document.createElement("details");
    disclosure.className = "sources-disclosure";
    const summary = document.createElement("summary");
    summary.textContent = `${sources.length} 条公开资料来源`;
    const list = document.createElement("ul");
    list.className = "source-list";

    sources.forEach((source) => {
      const item = document.createElement("li");
      item.className = "source-item";
      const name = document.createElement("span");
      name.textContent = `${source.title} / ${source.section}`;
      const file = document.createElement("small");
      file.textContent = typeof source.source === "string" ? source.source : "公开资料";
      item.append(name, file);
      list.append(item);
    });

    disclosure.append(summary, list);
    container.append(disclosure);
  }

  function restoreMessages() {
    state.messages = loadConversation();
    state.messages.forEach((record) => {
      if (record.role === "user") appendUserMessage(record);
      else appendAssistantMessage(record);
    });
  }

  function renderSuggestions() {
    elements.suggestions.replaceChildren();
    elements.suggestions.hidden = false;

    recommendations[state.mode].forEach((question) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "suggestion-button";
      button.textContent = question;
      button.disabled = state.loading || state.actionBusy;
      button.addEventListener("click", () => {
        if (!state.loading) submitMessage(question);
      });
      elements.suggestions.append(button);
    });
  }

  function setMode(mode, { focus = false } = {}) {
    if (!modeCopy[mode] || state.loading || state.actionBusy) return;
    state.mode = mode;
    elements.modeCaption.textContent = modeCopy[mode].caption;

    elements.modeOptions.forEach((button) => {
      const active = button.dataset.mode === mode;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-checked", String(active));
      button.tabIndex = active ? 0 : -1;
      if (active && focus) button.focus();
    });

    renderSuggestions();
    state.orbit?.setMode(mode);
  }

  function showTyping() {
    removeTyping();
    state.typingNode = elements.typingTemplate.content.firstElementChild.cloneNode(true);
    insertBeforeSuggestions(state.typingNode);
    elements.suggestions.hidden = true;
    scrollToBottom();
  }

  function removeTyping() {
    state.typingNode?.remove();
    state.typingNode = null;
  }

  function showError(message) {
    removeError();
    const notice = document.createElement("div");
    notice.className = "error-notice";
    notice.dataset.conversationMessage = "true";
    notice.setAttribute("role", "alert");

    const copy = document.createElement("span");
    copy.textContent = message;
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "retry-button";
    retry.textContent = "重试";
    retry.addEventListener("click", retryLastRequest);
    notice.append(copy, retry);

    elements.conversationLog.insertBefore(notice, elements.suggestions);
    state.errorNode = notice;
    elements.suggestions.hidden = false;
    scrollToBottom();
  }

  function removeError() {
    state.errorNode?.remove();
    state.errorNode = null;
  }

  function pendingActionFromPayload(payload) {
    const raw = payload?.pending_action;
    if (!raw || typeof raw !== "object") return null;

    const passwordField = Array.isArray(raw.fields)
      ? raw.fields.find(
          (field) =>
            field &&
            field.name === "password" &&
            field.input_type === "password" &&
            typeof field.label === "string",
        )
      : null;
    if (
      !passwordField ||
      typeof raw.action_id !== "string" ||
      typeof raw.confirmation_token !== "string" ||
      typeof raw.title !== "string" ||
      typeof raw.summary !== "string" ||
      typeof raw.confirm_label !== "string"
    ) {
      return null;
    }

    const expiresAt = Date.parse(raw.expires_at);
    return {
      actionId: raw.action_id,
      confirmationToken: raw.confirmation_token,
      title: raw.title.trim().slice(0, 160),
      summary: raw.summary.trim().slice(0, 600),
      confirmLabel: raw.confirm_label.trim().slice(0, 80),
      passwordField: {
        label: passwordField.label.trim().slice(0, 80),
        autocomplete:
          typeof passwordField.autocomplete === "string"
            ? passwordField.autocomplete.slice(0, 80)
            : "current-password",
        minLength: Number.isInteger(passwordField.min_length) ? passwordField.min_length : 0,
        maxLength: Number.isInteger(passwordField.max_length) ? passwordField.max_length : 0,
      },
      expiresAt: Number.isFinite(expiresAt) ? expiresAt : 0,
    };
  }

  function clearPendingAction() {
    if (!elements.actionRegion) return;
    wipeOneTimeSecrets(elements.actionRegion);
    if (activeActionCard) {
      const ticket = actionTickets.get(activeActionCard);
      if (ticket?.expiryTimer) window.clearTimeout(ticket.expiryTimer);
      actionTickets.delete(activeActionCard);
    }
    activeActionCard = null;
    elements.actionRegion.replaceChildren();
    elements.actionRegion.hidden = true;
  }

  function renderPendingAction(action) {
    if (!action || !elements.actionRegion) return;
    wipeOneTimeSecrets(elements.actionRegion);
    if (activeActionCard) {
      const previousTicket = actionTickets.get(activeActionCard);
      if (previousTicket?.expiryTimer) window.clearTimeout(previousTicket.expiryTimer);
      actionTickets.delete(activeActionCard);
      activeActionCard.remove();
    }
    elements.actionRegion.replaceChildren();

    const card = document.createElement("article");
    card.className = "action-card";
    card.dataset.state = "pending";

    const heading = document.createElement("div");
    heading.className = "action-heading";
    const eyebrow = document.createElement("span");
    eyebrow.className = "action-eyebrow";
    eyebrow.textContent = "需要确认";
    const title = document.createElement("h2");
    title.textContent = action.title || "待确认操作";
    const summary = document.createElement("p");
    summary.className = "action-summary";
    summary.textContent = action.summary;
    heading.append(eyebrow, title, summary);

    const form = document.createElement("form");
    form.className = "action-form";
    form.noValidate = true;
    const field = document.createElement("div");
    field.className = "action-field";
    const inputId = `action-password-${Math.random().toString(36).slice(2, 10)}`;
    const label = document.createElement("label");
    label.htmlFor = inputId;
    label.textContent = action.passwordField.label || "确认密码";
    const password = document.createElement("input");
    password.id = inputId;
    password.name = "password";
    password.type = "password";
    password.autocomplete = action.passwordField.autocomplete || "current-password";
    password.required = true;
    if (action.passwordField.minLength > 0) password.minLength = action.passwordField.minLength;
    if (action.passwordField.maxLength > 0) password.maxLength = action.passwordField.maxLength;
    field.append(label, password);

    const controls = document.createElement("div");
    controls.className = "action-controls";
    const confirm = document.createElement("button");
    confirm.className = "action-confirm";
    confirm.type = "submit";
    confirm.textContent = action.confirmLabel || "确认";
    const cancel = document.createElement("button");
    cancel.className = "action-cancel";
    cancel.type = "button";
    cancel.textContent = "取消";
    controls.append(confirm, cancel);

    const footer = document.createElement("div");
    footer.className = "action-footer";
    const expiry = document.createElement("span");
    expiry.className = "action-expiry";
    expiry.textContent = actionExpiryCopy(action.expiresAt);
    const status = document.createElement("span");
    status.className = "action-status";
    status.setAttribute("role", "status");
    footer.append(expiry, status);
    form.append(field, controls, footer);
    card.append(heading, form);

    actionTickets.set(card, action);
    activeActionCard = card;
    elements.actionRegion.hidden = false;
    elements.actionRegion.append(card);
    form.addEventListener("submit", (event) => submitActionConfirmation(event, card));
    cancel.addEventListener("click", () => cancelPendingAction(card));

    if (action.expiresAt && action.expiresAt <= Date.now()) {
      expirePendingAction(card);
    } else if (action.expiresAt) {
      action.expiryTimer = window.setTimeout(
        () => expirePendingAction(card),
        Math.max(0, action.expiresAt - Date.now()),
      );
    }
    scrollToBottom();
  }

  function actionExpiryCopy(expiresAt) {
    if (!expiresAt) return "请尽快确认";
    try {
      const time = new Intl.DateTimeFormat("zh-CN", {
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(expiresAt));
      return `请在 ${time} 前确认`;
    } catch (_error) {
      return "请尽快确认";
    }
  }

  function setActionBusy(card, busy) {
    const input = card.querySelector('input[name="password"]');
    const confirm = card.querySelector(".action-confirm");
    const cancel = card.querySelector(".action-cancel");
    card.dataset.state = busy ? "submitting" : "pending";
    input.disabled = busy;
    confirm.disabled = busy;
    cancel.disabled = busy;
    if (activeActionCard === card) state.actionBusy = busy;
    updateComposerState();
    renderSuggestions();
  }

  function setActionStatus(card, message) {
    const status = card.querySelector(".action-status");
    status.textContent = message;
  }

  function finishPendingAction(card, stateName, message) {
    const ticket = actionTickets.get(card);
    if (ticket?.expiryTimer) window.clearTimeout(ticket.expiryTimer);
    actionTickets.delete(card);
    if (activeActionCard === card) activeActionCard = null;
    state.actionBusy = false;
    const input = card.querySelector('input[name="password"]');
    input.value = "";
    input.disabled = true;
    card.querySelector(".action-confirm").disabled = true;
    card.querySelector(".action-cancel").disabled = true;
    card.dataset.state = stateName;
    setActionStatus(card, message);
    updateComposerState();
    renderSuggestions();
  }

  function expirePendingAction(card) {
    if (!actionTickets.has(card)) return;
    renderTerminalAction(card, "expired", "确认已过期", "这次没有执行账号创建，请在对话中重新发起。");
  }

  function actionErrorMessage(status, code = "") {
    if (status === 410) return "操作已过期，请重新发起。";
    if (status === 409 && code === "registration_rejected") {
      return "注册未完成，用户名可能已被使用。请关闭后换一个用户名重新发起。";
    }
    if (status === 409) return "该操作已处理，不能重复执行。";
    if (status === 403 || status === 404) return "该操作不属于当前对话，请重新发起。";
    if (status === 422) return "密码不符合要求，请检查后重试。";
    if (status === 429) return "操作过于频繁，请稍后再试。";
    if (status === 502) return "注册服务未完成操作，请重新发起。";
    if (status === 504) return "远端结果无法确认，请先尝试登录，不要重复创建。";
    return "暂时无法完成操作，请稍后重试。";
  }

  async function submitActionConfirmation(event, card) {
    event.preventDefault();
    const ticket = actionTickets.get(card);
    const input = card.querySelector('input[name="password"]');
    if (!ticket || !input || card.dataset.state !== "pending") return;
    if (!input.value) {
      input.focus();
      return;
    }
    const password = input.value;
    input.value = "";
    setActionBusy(card, true);
    setActionStatus(card, "正在确认…");
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), ACTION_REQUEST_TIMEOUT);

    try {
      const response = await fetch(
        `/api/agent/actions/${encodeURIComponent(ticket.actionId)}/confirm`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ confirmation_token: ticket.confirmationToken, password }),
          signal: controller.signal,
        },
      );
      let payload = null;
      try {
        payload = await response.json();
      } catch (_error) {
        payload = null;
      }
      if (!response.ok || payload?.status !== "succeeded") {
        const errorCode =
          payload?.detail && typeof payload.detail === "object"
            ? String(payload.detail.code || "")
            : "";
        const error = new ActionRequestError(actionErrorMessage(response.status, errorCode));
        error.status = response.status;
        error.code = errorCode;
        throw error;
      }

      // A cleared conversation must not reintroduce a secret from an in-flight response.
      if (!actionTickets.has(card) || !card.isConnected) return;

      const oneTimeSecret =
        payload.one_time_secret &&
        typeof payload.one_time_secret.name === "string" &&
        typeof payload.one_time_secret.value === "string" &&
        payload.one_time_secret.value
          ? payload.one_time_secret
          : null;
      renderSuccessfulAction(card, oneTimeSecret);
    } catch (error) {
      if (error instanceof ActionRequestError && [422, 429].includes(error.status)) {
        setActionBusy(card, false);
        setActionStatus(card, error.message);
      } else if (error instanceof ActionRequestError) {
        renderTerminalAction(
          card,
          error.status === 410 ? "expired" : "error",
          error.code === "registration_rejected" ? "未能创建账号" : "操作已结束",
          error.message,
        );
      } else if (actionTickets.has(card)) {
        renderTerminalAction(
          card,
          "error",
          "无法确认创建结果",
          "确认结果没有返回，请先尝试登录，不要重复创建。",
        );
      }
    } finally {
      window.clearTimeout(timeout);
    }
  }

  async function cancelPendingAction(card) {
    const ticket = actionTickets.get(card);
    if (!ticket || card.dataset.state !== "pending") return;
    card.querySelector('input[name="password"]').value = "";
    setActionBusy(card, true);
    setActionStatus(card, "正在取消…");

    try {
      const response = await fetch(
        `/api/agent/actions/${encodeURIComponent(ticket.actionId)}/cancel`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ confirmation_token: ticket.confirmationToken }),
        },
      );
      if (!response.ok) {
        const error = new ActionRequestError(actionErrorMessage(response.status));
        error.status = response.status;
        throw error;
      }
      renderTerminalAction(card, "cancelled", "操作已取消", "这次没有执行账号创建。");
    } catch (error) {
      if (error instanceof ActionRequestError && [403, 404, 409, 410].includes(error.status)) {
        renderTerminalAction(
          card,
          error.status === 410 ? "expired" : "error",
          error.status === 410 ? "确认已过期" : "操作已结束",
          error.message,
        );
      } else if (actionTickets.has(card)) {
        setActionBusy(card, false);
        setActionStatus(card, "暂时无法取消操作，请稍后重试。");
      }
    }
  }

  function renderOneTimeSecret(card, secret) {
    const section = document.createElement("div");
    section.className = "one-time-secret";
    const label = document.createElement("label");
    const secretId = `one-time-secret-${Math.random().toString(36).slice(2, 10)}`;
    label.htmlFor = secretId;
    const secretName = secret.name.trim().slice(0, 80);
    label.textContent = secretName.toLowerCase() === "apikey" ? "API Key" : secretName || "一次性密钥";
    const row = document.createElement("div");
    row.className = "secret-row";
    const value = document.createElement("input");
    value.id = secretId;
    value.type = "password";
    value.readOnly = true;
    value.value = secret.value;
    secret.value = "";
    value.autocomplete = "off";
    value.spellcheck = false;
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "secret-button";
    toggle.textContent = "显示";
    toggle.addEventListener("click", () => {
      const hidden = value.type === "password";
      value.type = hidden ? "text" : "password";
      toggle.textContent = hidden ? "隐藏" : "显示";
    });
    const copy = document.createElement("button");
    copy.type = "button";
    copy.className = "secret-button";
    copy.textContent = "复制";
    copy.addEventListener("click", () => copyOneTimeSecret(value, copy));
    row.append(value, toggle, copy);
    section.append(label, row);
    card.append(section);
  }

  function wipeOneTimeSecrets(container) {
    container?.querySelectorAll(".one-time-secret input").forEach((input) => {
      input.value = "";
      input.type = "password";
    });
  }

  function dismissActionResult(card) {
    wipeOneTimeSecrets(card);
    actionTickets.delete(card);
    if (activeActionCard === card) activeActionCard = null;
    card.replaceChildren();
    card.remove();
    if (!elements.actionRegion.querySelector(".action-card")) {
      elements.actionRegion.replaceChildren();
      elements.actionRegion.hidden = true;
    }
    state.actionBusy = false;
    updateComposerState();
    renderSuggestions();
    elements.messageInput.focus({ preventScroll: true });
  }

  function renderSuccessfulAction(card, secret) {
    finishPendingAction(card, "succeeded", "操作已完成。");

    const heading = card.querySelector(".action-heading");
    heading.querySelector(".action-eyebrow").textContent = "创建成功";
    heading.querySelector("h2").textContent = "账号已创建";
    heading.querySelector(".action-summary").textContent = secret
      ? "请复制并妥善保存下面的 API Key；点击完成后，它会从本页清除。"
      : "账号已创建，但注册服务没有返回可展示的 API Key。请先尝试登录，不要重复创建。";

    const form = card.querySelector(".action-form");
    const password = form?.querySelector('input[name="password"]');
    if (password) password.value = "";
    form?.remove();

    if (secret) renderOneTimeSecret(card, secret);

    const footer = document.createElement("div");
    footer.className = "action-result-footer";
    const note = document.createElement("span");
    note.className = "action-result-note";
    note.textContent = secret ? "API Key 仅显示这一次" : "创建结果已返回";
    const done = document.createElement("button");
    done.type = "button";
    done.className = "action-complete";
    done.textContent = "完成";
    done.addEventListener("click", () => dismissActionResult(card));
    footer.append(note, done);
    card.append(footer);

    activeActionCard = card;
    state.actionBusy = true;
    updateComposerState();
    renderSuggestions();
    scrollToBottom();
  }

  function renderTerminalAction(card, stateName, title, message) {
    finishPendingAction(card, stateName, message);

    const heading = card.querySelector(".action-heading");
    heading.querySelector(".action-eyebrow").textContent = "操作结果";
    heading.querySelector("h2").textContent = title;
    heading.querySelector(".action-summary").textContent = message;

    const form = card.querySelector(".action-form");
    const password = form?.querySelector('input[name="password"]');
    if (password) password.value = "";
    form?.remove();

    const footer = document.createElement("div");
    footer.className = "action-result-footer is-end-only";
    const close = document.createElement("button");
    close.type = "button";
    close.className = "action-complete";
    close.textContent = "关闭";
    close.addEventListener("click", () => dismissActionResult(card));
    footer.append(close);
    card.append(footer);

    activeActionCard = card;
    scrollToBottom();
  }

  async function copyOneTimeSecret(input, button) {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(input.value);
      } else {
        input.select();
        if (!document.execCommand("copy")) throw new Error("Copy failed");
        input.blur();
      }
      button.textContent = "已复制";
      window.setTimeout(() => {
        button.textContent = "复制";
      }, 1800);
    } catch (_error) {
      button.textContent = "无法复制";
      window.setTimeout(() => {
        button.textContent = "复制";
      }, 1800);
    }
  }

  function retryLastRequest() {
    if (state.loading || !state.lastFailedRequest) return;
    const request = state.lastFailedRequest;
    removeError();
    requestAgent(request.message, request.history, request.mode);
  }

  function parseErrorPayload(payload, status) {
    const detail = payload?.detail;
    const code = detail && typeof detail === "object" ? detail.code : "";
    const message =
      detail && typeof detail === "object" && typeof detail.message === "string"
        ? detail.message.trim()
        : "";

    if (status === 503 && code === "model_not_configured") {
      return message || "模型还没有配置完成，暂时无法回复。";
    }
    if (status === 503 && code === "agent_busy") {
      return message || "Agent 正在处理其他对话，请稍后再试。";
    }
    if (status === 422) return "这条消息无法处理，请缩短后再试。";
    if (typeof detail === "string" && detail.trim()) return detail.trim();
    if (message) return message;
    if (status === 503) return "Agent 服务暂时不可用，请稍后再试。";
    return "回复没有成功，请稍后再试。";
  }

  async function requestAgent(message, history, requestedMode) {
    state.loading = true;
    updateComposerState();
    renderSuggestions();
    showTyping();

    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 130000);

    let streamingNode = null;
    let streamedAnswer = "";

    try {
      const response = await fetch("/api/agent/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/x-ndjson" },
        body: JSON.stringify({ message, history, mode: requestedMode }),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorPayload = null;
        try {
          errorPayload = await response.json();
        } catch (_error) {
          errorPayload = null;
        }
        throw new AgentRequestError(parseErrorPayload(errorPayload, response.status));
      }
      if (!response.body) throw new AgentRequestError("当前浏览器无法读取流式回复。");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let payload = null;

      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (!line.trim()) continue;
          let event;
          try {
            event = JSON.parse(line);
          } catch (_error) {
            throw new AgentRequestError("流式回复格式不完整，请重新提问。");
          }
          if (event.type === "delta" && typeof event.text === "string") {
            if (!streamingNode) {
              removeTyping();
              streamingNode = beginStreamingAssistantMessage();
            }
            streamedAnswer += event.text;
            streamingNode.querySelector(".message-content").textContent = streamedAnswer;
          } else if (event.type === "done") {
            payload = event.response;
          } else if (event.type === "error") {
            throw new AgentRequestError(
              typeof event.message === "string" && event.message.trim()
                ? event.message.trim()
                : "回复没有成功，请稍后再试。",
            );
          }
        }
        if (done) break;
      }

      if (!payload || typeof payload.answer !== "string" || !payload.answer.trim()) {
        throw new AgentRequestError("Agent 返回了空内容，请重新提问。");
      }

      const pendingAction = pendingActionFromPayload(payload);

      const record = {
        role: "assistant",
        content: payload.answer.trim(),
        meta: {
          mode: ["knowledge", "chat"].includes(payload.mode)
            ? payload.mode
            : requestedMode === "chat"
              ? "chat"
              : "knowledge",
          grounded: Boolean(payload.grounded),
          sources: Array.isArray(payload.sources)
            ? payload.sources.filter(isValidSource).slice(0, 10)
            : [],
          requestId: typeof payload.request_id === "string" ? payload.request_id : "",
        },
      };

      removeTyping();
      if (!streamingNode) streamingNode = beginStreamingAssistantMessage();
      finishStreamingAssistantMessage(streamingNode, record);
      state.messages.push(record);
      state.messages = state.messages.slice(-MAX_HISTORY_MESSAGES);
      state.lastFailedRequest = null;
      saveConversation();
      renderPendingAction(pendingAction);
    } catch (error) {
      removeTyping();
      if (streamingNode) streamingNode.remove();
      state.lastFailedRequest = { message, history, mode: requestedMode };
      const text =
        error?.name === "AbortError"
          ? "等待回复超时，请稍后重试。"
          : error instanceof AgentRequestError
            ? error.message
            : "暂时无法连接 Agent 服务，请稍后重试。";
      showError(text);
    } finally {
      window.clearTimeout(timeout);
      state.loading = false;
      updateComposerState();
      renderSuggestions();
    }
  }

  function submitMessage(rawMessage) {
    if (state.loading || state.actionBusy) return;
    const message = String(rawMessage || "").trim();
    if (!message) return;

    const clippedMessage = message.slice(0, MAX_INPUT_LENGTH);
    const priorHistory = historyPayload(state.messages);
    const record = { role: "user", content: clippedMessage };

    removeError();
    state.messages.push(record);
    state.messages = state.messages.slice(-MAX_HISTORY_MESSAGES);
    appendUserMessage(record);
    saveConversation();

    elements.messageInput.value = "";
    resizeTextarea();
    updateComposerState();
    requestAgent(clippedMessage, priorHistory, state.mode);
  }

  function resizeTextarea() {
    const input = elements.messageInput;
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 132)}px`;
  }

  function updateComposerState() {
    const length = Array.from(elements.messageInput.value).length;
    elements.sendButton.disabled =
      state.loading || state.actionBusy || !elements.messageInput.value.trim();
    elements.characterCount.textContent = length >= 1600 ? `${length}/${MAX_INPUT_LENGTH}` : "";
    elements.modeOptions.forEach((button) => {
      button.disabled = state.loading || state.actionBusy;
    });
    elements.clearConversation.disabled = state.loading || state.actionBusy;
  }

  function scrollToBottom(smooth = true) {
    window.requestAnimationFrame(() => {
      elements.conversationLog.scrollTo({
        top: elements.conversationLog.scrollHeight,
        behavior: smooth && !prefersReducedMotion() ? "smooth" : "auto",
      });
    });
  }

  function prefersReducedMotion() {
    return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  }

  async function checkHealth() {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 6000);

    try {
      const response = await fetch("/api/agent/health", {
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Health check failed");
      const payload = await response.json();
      const documents = Number.isFinite(payload.knowledge_documents)
        ? payload.knowledge_documents
        : 0;
      const chunks = Number.isFinite(payload.knowledge_chunks) ? payload.knowledge_chunks : 0;

      elements.knowledgeCount.textContent = `${documents} 份 / ${chunks} 段`;
      elements.healthStatus.title = `模型：${payload.model || "未提供"}；公开资料：${documents} 份`;
      if (payload.status === "configured") {
        elements.healthStatus.dataset.state = "ready";
        elements.healthText.textContent = "Agent 已配置";
      } else {
        elements.healthStatus.dataset.state = "warning";
        elements.healthText.textContent = "模型待配置";
      }
    } catch (_error) {
      elements.healthStatus.dataset.state = "error";
      elements.healthText.textContent = "服务未连接";
      elements.healthStatus.title = "健康检查未通过";
      elements.knowledgeCount.textContent = "--";
    } finally {
      window.clearTimeout(timeout);
    }
  }

  class AgentRequestError extends Error {
    constructor(message) {
      super(message);
      this.name = "AgentRequestError";
    }
  }

  class ActionRequestError extends Error {
    constructor(message) {
      super(message);
      this.name = "ActionRequestError";
      this.status = 0;
      this.code = "";
    }
  }

  function createKnowledgeOrbit(canvas) {
    if (!canvas) return null;
    const context = canvas.getContext("2d");
    if (!context) return null;
    const container = canvas.parentElement;
    const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    let reducedMotion = motionQuery.matches;
    let activeMode = "auto";
    let width = 0;
    let height = 0;
    let frame = 0;
    const fontFamily = getComputedStyle(document.body).fontFamily;
    let pointer = { x: 0.5, y: 0.5, active: false };
    const nodes = [
      { label: "经历", x: 0.13, y: 0.33, color: "#4c6d59", phase: 0.2 },
      { label: "项目", x: 0.25, y: 0.78, color: "#e89371", phase: 1.6 },
      { label: "AI Agent", x: 0.76, y: 0.2, color: "#5068c9", phase: 2.8 },
      { label: "产品", x: 0.86, y: 0.63, color: "#4c6d59", phase: 4.2 },
      { label: "此刻", x: 0.62, y: 0.88, color: "#b4c950", phase: 5.4 },
    ];

    function resize() {
      const bounds = container.getBoundingClientRect();
      width = Math.max(1, bounds.width);
      height = Math.max(1, bounds.height);
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      restart();
    }

    function nodePosition(node, time) {
      const drift = reducedMotion ? 0 : Math.sin(time * 0.00045 + node.phase) * 3;
      let x = node.x * width + drift;
      let y = node.y * height + Math.cos(time * 0.00038 + node.phase) * (reducedMotion ? 0 : 2.5);

      if (pointer.active && !reducedMotion) {
        const pointerX = pointer.x * width;
        const pointerY = pointer.y * height;
        const distance = Math.hypot(pointerX - x, pointerY - y);
        const influence = Math.max(0, 1 - distance / 130);
        x += (pointerX - x) * influence * 0.08;
        y += (pointerY - y) * influence * 0.08;
      }
      return { x, y };
    }

    function draw(time) {
      frame = 0;
      context.clearRect(0, 0, width, height);
      const center = { x: width * 0.5, y: height * 0.5 };
      const positions = nodes.map((node) => nodePosition(node, time));

      context.save();
      context.strokeStyle = "rgba(76, 109, 89, 0.11)";
      context.lineWidth = 1;
      [Math.min(width, height) * 0.26, Math.min(width, height) * 0.43].forEach((radius) => {
        context.beginPath();
        context.arc(center.x, center.y, radius, 0, Math.PI * 2);
        context.stroke();
      });
      context.restore();

      positions.forEach((position, index) => {
        const node = nodes[index];
        const emphasis = activeMode === "chat" ? 0.42 : 0.7;
        context.beginPath();
        context.moveTo(center.x, center.y);
        const bend = (index % 2 ? 1 : -1) * 10;
        context.quadraticCurveTo(
          (center.x + position.x) / 2 + bend,
          (center.y + position.y) / 2 - bend,
          position.x,
          position.y,
        );
        context.strokeStyle = `rgba(76, 109, 89, ${emphasis * 0.25})`;
        context.lineWidth = 1;
        context.stroke();

        context.beginPath();
        context.arc(position.x, position.y, activeMode === "knowledge" ? 5 : 4, 0, Math.PI * 2);
        context.fillStyle = node.color;
        context.fill();

        context.beginPath();
        context.arc(position.x, position.y, 9, 0, Math.PI * 2);
        context.strokeStyle = `${node.color}35`;
        context.stroke();

        context.fillStyle = "#68716b";
        context.font = `500 ${width < 180 ? 8 : 10}px ${fontFamily}`;
        context.textAlign = position.x < center.x ? "right" : "left";
        context.textBaseline = "middle";
        context.fillText(node.label, position.x + (position.x < center.x ? -11 : 11), position.y);
      });

      if (!reducedMotion) frame = window.requestAnimationFrame(draw);
    }

    function restart() {
      if (frame) window.cancelAnimationFrame(frame);
      frame = 0;
      draw(performance.now());
    }

    function onPointerMove(event) {
      const bounds = container.getBoundingClientRect();
      pointer = {
        x: (event.clientX - bounds.left) / bounds.width,
        y: (event.clientY - bounds.top) / bounds.height,
        active: true,
      };
      if (reducedMotion) draw(performance.now());
    }

    function onMotionChange(event) {
      reducedMotion = event.matches;
      restart();
    }

    container.addEventListener("pointermove", onPointerMove, { passive: true });
    container.addEventListener("pointerleave", () => {
      pointer.active = false;
    });
    if (typeof motionQuery.addEventListener === "function") {
      motionQuery.addEventListener("change", onMotionChange);
    } else {
      motionQuery.addListener(onMotionChange);
    }

    if ("ResizeObserver" in window) new ResizeObserver(resize).observe(container);
    else window.addEventListener("resize", resize, { passive: true });
    resize();

    return {
      setMode(mode) {
        activeMode = mode;
        if (reducedMotion) draw(performance.now());
      },
    };
  }

  function bindEvents() {
    elements.chatForm.addEventListener("submit", (event) => {
      event.preventDefault();
      submitMessage(elements.messageInput.value);
    });

    elements.messageInput.addEventListener("input", () => {
      resizeTextarea();
      updateComposerState();
    });

    elements.messageInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        submitMessage(elements.messageInput.value);
      }
    });

    elements.modeOptions.forEach((button, index) => {
      button.addEventListener("click", () => setMode(button.dataset.mode));
      button.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
        event.preventDefault();
        const offset = event.key === "ArrowRight" ? 1 : -1;
        const target = elements.modeOptions[(index + offset + elements.modeOptions.length) % 3];
        setMode(target.dataset.mode, { focus: true });
      });
    });

    elements.clearConversation.addEventListener("click", clearConversation);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) checkHealth();
    });
  }

  function initialize() {
    setConversationDate();
    restoreMessages();
    bindEvents();
    state.orbit = createKnowledgeOrbit(elements.canvas);
    setMode("auto");
    resizeTextarea();
    updateComposerState();
    checkHealth();
    window.setInterval(checkHealth, 60000);
    if (state.messages.length) scrollToBottom(false);
  }

  initialize();
})();
