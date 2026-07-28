# 我搭建的 Bandao AI 平台

## 平台现在是什么

Bandao AI 是我搭建并且自己日常使用的 AI 模型代理平台，网站地址是 https://www.bandao-ai.com/ 。它为账户提供统一的 API 入口和控制台，API 基础地址是 https://www.bandao-ai.com/v1 。

我还在继续扩展这个平台。这里陈述的是截至 2026 年 7 月 27 日已经能从网站、公开接口或前端源码确认的功能，不把计划中的能力写成已经上线的能力。

## 当前网站页面

网站当前包含首页、账户注册和登录、控制台、模型定价页、联系页、图片工作台、视频工作台，以及 Codex、Claude Code 和 OpenClaw 的接入页。

- 控制台：https://www.bandao-ai.com/dashboard/overview
- 模型与定价：https://www.bandao-ai.com/pricing
- 图片工作台：https://www.bandao-ai.com/bandao-home/image/
- 视频工作台：https://www.bandao-ai.com/bandao-home/video/
- Codex 接入：https://www.bandao-ai.com/bandao-home/codex/
- Claude Code 接入：https://www.bandao-ai.com/bandao-home/claude-code/
- OpenClaw 接入：https://www.bandao-ai.com/bandao-home/openclaw/
- 联系页：https://www.bandao-ai.com/bandao-home/contact/

我在 2026 年 7 月 27 日检查这些公开页面时，它们都能正常返回网页内容。

## 前端实现

当前独立官网前端使用 React。首页、联系页、图片工作台和视频工作台由访问路径决定显示哪个页面；控制台、登录、注册和定价页则链接到平台现有页面。

图片与视频并不只是首页上的介绍入口。前端源码中有实际的图片生成请求、提示词辅助、视频脚本生成、任务提交、任务轮询和本地最近记录逻辑。

## New API 的关系与事实边界

网站页脚链接到开源项目 QuantumNous/new-api，线上公开状态接口也返回 New API 的版本标识。2026 年 7 月 27 日线上状态返回的标识是 `v1.0.0-rc.15`。

当前本地的 Bandao 平台工程没有包含一份独立的 New API Go 后端源码，因此我不能只根据这份前端工程说明线上所有后端实现细节。知识库只记录网站实际使用的接口、线上可验证的响应边界，以及上游公开源码能确认但不会被描述成线上必然启用的能力。

## 不进入公开知识库的内容

渠道账号、上游供应商、成本和利润、内部倍率、路由权重、服务器地址和路径、监控明细、用户数据、任务标识、日志、Cookie、Session、密码、Token 和 API Key 都不进入公开知识库。首页里无法从可审计数据验证的用户数、可用性、供应商数和累计调用量也不作为事实引用。
