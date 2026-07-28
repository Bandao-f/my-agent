"""Conversation-aware query expansion for public personal documents."""

from __future__ import annotations

import re
from collections.abc import Sequence

from personal_agent.domain.contracts import HistoryMessage
from personal_agent.domain.identity import DEFAULT_AGENT_IDENTITY, AgentIdentity

_FOLLOW_UP_MARKERS = ("那", "这个", "它", "第二个", "第一个", "具体", "后来", "还有", "呢")
_RETRIEVAL_EXPANSIONS = (
    (re.compile(r"(?:简历|个人履历)"), "个人资料 基本信息 工作经历 教育经历 使用过的技术"),
    (re.compile(r"职业生涯"), "工作经历 任职 公司"),
    (
        re.compile(r"(?:自我介绍|介绍.*你自己|你是做什么的|什么样的人)"),
        "个人资料 基本信息 工作经历 个人画像 合作方式 爱好",
    ),
    (
        re.compile(
            r"(?:现在|目前|最近).*(?:忙|在做|做什么|做啥|干嘛|研究|折腾|学习|自学|在学|关注|状态)"
        ),
        "最近在做的事 当前状态 研究 学习 关注",
    ),
    (
        re.compile(r"(?:毕业|加入|入职|离职|离开)"),
        "教育经历 工作经历 职业选择",
    ),
    (re.compile(r"(?:做过|参与过|负责过).*(?:项目)"), "项目经历 职责 方案 结果 反思"),
    (
        re.compile(r"(?:性格|为人|评价|相处|合作|沟通)"),
        "个人画像 朋友评价 性格 合作 沟通",
    ),
    (
        re.compile(r"(?:爱好|兴趣|游戏|运动|旅行|放松)"),
        "个人画像 爱好 兴趣 日常",
    ),
    (re.compile(r"(?:压力|失败|缓解|应对)"), "面对压力 失败 应对方式"),
    (re.compile(r"冲突"), "面对冲突 合作方式 沟通"),
    (
        re.compile(r"(?:最想完成|当前目标|现在的目标|目前的目标|最重要的目标|想做成)"),
        "当前目标 计划 最近在做的事",
    ),
    (re.compile(r"(?:技术栈|用.*技术|会.*技术)"), "使用过的技术 技术经验"),
    (re.compile(r"联系"), "联系方式 邮箱"),
    (re.compile(r"github.*(?:链接|地址|账号)"), "GitHub 地址 账号"),
)


def build_retrieval_query(
    message: str,
    history: Sequence[HistoryMessage],
    identity: AgentIdentity = DEFAULT_AGENT_IDENTITY,
) -> str:
    normalized = message.lower().strip()
    if len(normalized) > 24 or not any(marker in normalized for marker in _FOLLOW_UP_MARKERS):
        base_query = message
    else:
        previous_user_message = next(
            (item.content for item in reversed(history) if item.role == "user"),
            None,
        )
        base_query = f"{previous_user_message}\n{message}" if previous_user_message else message
    compact_query = "".join(base_query.lower().split())
    expansions: list[str] = []
    compact_names = ["".join(name.lower().split()) for name in identity.names]
    if any(name and name in compact_query for name in compact_names):
        expansions.append(f"{' '.join(identity.names)} 网名 真名 身份")
    expansions.extend(
        expansion for pattern, expansion in _RETRIEVAL_EXPANSIONS if pattern.search(compact_query)
    )
    if not expansions:
        return base_query
    return f"{base_query}\n{' '.join(dict.fromkeys(expansions))}"


__all__ = ["build_retrieval_query"]
