# Bandao AI 的客户端接入

## Codex

Codex 接入页是 https://www.bandao-ai.com/bandao-home/codex/ 。当前配置把 provider 命名为 `bandao`，基础地址设为 https://www.bandao-ai.com/v1 ，默认模型设为 `gpt-5.5`，并使用 `responses` 作为 wire API。

网站提供 Windows 和 macOS 配置助手。助手会先检查 Key 能否在 `/v1/models` 中看到默认模型；然后备份已有的 Codex 配置，更新 `~/.codex/config.toml` 中的模型和 provider，并设置 Bandao 与 OpenAI 兼容环境变量。

下载的配置助手可能包含用户自己的 API Key。运行完成后应删除该文件；需要恢复时使用页面生成的恢复助手。默认模型和配置格式是截至 2026 年 7 月 27 日的当前设置，之后可能调整。

## Claude Code

Claude Code 接入页是 https://www.bandao-ai.com/bandao-home/claude-code/ 。当前接入流程使用 `Claude code cache` 分组，将 `ANTHROPIC_BASE_URL` 设置为 https://www.bandao-ai.com ，并写入 Anthropic 鉴权环境变量。当前配置里的默认模型是 `claude-opus-4-8`。

是否能使用该模型仍要以当前 Key 的 `/v1/models` 结果为准，不能只依据接入页里的默认值。

## OpenClaw

OpenClaw 接入页是 https://www.bandao-ai.com/bandao-home/openclaw/ 。当前配置使用 OpenAI-compatible provider，基础地址是 https://www.bandao-ai.com/v1 ，API 类型是 `openai-completions`，默认模型是 `gpt-5.5`。

当前 OpenClaw 指南还包含微信插件接入步骤。它属于客户端接入说明，不表示 Bandao 平台会读取或保存用户的微信内容。

OpenClaw 配置助手会把 Key 写入用户本机的客户端配置和相关环境变量。这些配置应当按凭据管理，不应放入项目仓库或发到聊天中。

## 共同排查顺序

接入失败时，先确认基础地址是否重复拼接 `/v1`，再确认 API Key 是否完整、Key 的分组是否能看到目标模型、客户端选择的接口类型是否与模型匹配。用 `/v1/models` 做可见性检查比依赖一份静态模型名单更可靠。

Codex、Claude Code 和 OpenClaw 的下载助手都可能包含用户自己的 Key。运行后应删除含 Key 的下载文件，并检查客户端本地配置的文件权限。
