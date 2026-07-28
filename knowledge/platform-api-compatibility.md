# Bandao AI 的 API 接口与兼容边界

## 基础地址与鉴权

Bandao AI 的模型 API 基础地址是 https://www.bandao-ai.com/v1 。需要鉴权的接口通过 `Authorization: Bearer` 请求头接收账户自己的 API Key。

## 当前能确认的接口

截至 2026 年 7 月 27 日，网站源码和线上未鉴权探测共同确认了下面这些入口。未带 Key 时它们返回 `401`，这只能证明路由存在并要求鉴权，不代表每个模型都支持每种请求格式。

- `GET /v1/models`：查询当前 Key 可见的模型。
- `POST /v1/chat/completions`：OpenAI Chat Completions 风格请求。
- `POST /v1/responses`：OpenAI Responses 风格请求，Codex 接入当前使用这个类型。
- `POST /v1/messages`：Anthropic Messages 风格请求。
- `POST /v1/images/generations`：文本生成图片请求。

图片工作台的图文生图通过 `/v1/responses` 和图片生成工具调用完成，纯文本生图通过 `/v1/images/generations` 完成。

## 兼容性不能一概而论

一个入口存在，不等于所有模型、分组、流式格式、工具调用和请求字段都完整兼容。实际能力同时取决于 Key 的分组、选中的模型、接口类型和当前路由配置。

网站公开定价目录为模型返回 `supported_endpoint_types`。客户端应先通过 `/v1/models` 核对模型可见性，再按照模型对应的接口类型发送最小请求。出现错误时，应保留 HTTP 状态和服务返回的公开错误信息，但不要记录完整 Key 或请求里的敏感正文。

`supported_endpoint_types` 是当前启用能力和模型元数据生成的目录声明，不是对每个模型和分组逐一完成的线上端到端测试。同样，`/v1/models` 能发现模型也不保证下一次生成请求必然成功。

## New API 上游源码边界

我在 2026 年 7 月 27 日只读核对过 `QuantumNous/new-api` 的公开上游源码。上游路由包含 Chat Completions、Responses、Anthropic Messages、图片生成和模型列表等入口，也包含多种渠道适配器。

同一份上游路由还包含 Completions、图片编辑、Embeddings、音频、Rerank、Gemini 和 Realtime 等处理入口，同时对 Files、Fine-tuning 和图片 Variations 等入口明确返回未实现。这是上游固定提交的代码状态，不是 Bandao 线上能力清单。

上游仓库的代码只能说明 New API 项目具备相应实现，不能单独证明 Bandao 线上启用了所有渠道、转换、重试或路由能力。Bandao 的知识回答不会把上游全部能力描述成自己的线上现状。
