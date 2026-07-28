# Bandao AI 的账户、API Key 与分组

## 注册与登录

Bandao AI 当前开放用户名和密码注册。注册入口是 https://www.bandao-ai.com/sign-up ，登录入口是 https://www.bandao-ai.com/sign-in 。2026 年 7 月 27 日公开状态接口显示注册、密码注册和密码登录处于开放状态。

接入页当前要求用户名只包含字母、数字、下划线或短横线，密码长度为 8 到 20 个字符，两次输入的密码必须一致。

## API Key

登录后可以在控制台管理 API Key。调用模型接口时，客户端使用 `Authorization: Bearer` 请求头携带自己的 Key。没有 Key 访问 `/v1/models` 或生成接口时，线上服务会返回 `401`。

API Key 是凭据，不属于个人 Agent 的知识。Agent 不应要求访客把现有 Key 发进普通聊天，也不应把密码或完整 Key 写入 Markdown、对话历史、浏览器本地存储、日志或 trace。

## 分组和 Key 限制决定可见模型

每个 Key 属于一个分组。网站从公开定价目录读取模型的 `enable_groups`，并据此显示某个分组可用的模型；带 Key 请求 `/v1/models` 可以核对该 Key 实际能看到的模型。

分组是第一层可见性边界。固定版本的 New API 上游源码还支持在单个 Key 上继续限制模型，因此 Key 实际可见范围可能比分组的公开目录更小。账户分组和 Key 分组也是不同层次的概念，不应混为同一个字段。

因此，“平台目录有这个模型”、“当前 Key 在 `/v1/models` 中能看到它”和“当前请求一定成功”是三个不同层次。遇到模型不可用时，先检查 Key 分组和 Key 自身的模型限制，再用 `/v1/models` 做发现，最后按模型对应的接口类型发送最小请求核验。

## 接入页自动创建的 Key

Codex 注册接入流程当前默认使用 `gpt_mixed` 分组。Claude Code 接入流程当前使用 `Claude code cache` 分组。OpenClaw 注册接入流程没有另行指定分组时，当前回退到 `gpt_mixed`。图片工作台会查找或创建 `image-2-生图` 分组的 Key；图片提示词辅助会使用 `gpt_mixed` 分组。

这些是当前前端配置，不是永久规则。具体模型和分组应以带同步时间的在线目录快照及账户实际的 `/v1/models` 结果为准。
