"""Run a real-model smoke suite for the unified Agent tool loop."""

from __future__ import annotations

import asyncio
import json

from personal_agent.app.bootstrap import create_agent_components
from personal_agent.domain.question import Question


async def main() -> None:
    components = create_agent_components()
    cases = [
        ("capability-smoke", "你可以做啥？"),
        ("career-smoke", "告诉我你的完整工作履历"),
        ("career-smoke", "我是问你工作履历哦，不是某一段"),
        ("project-smoke", "讲讲阶梯计费项目为什么重构"),
        ("chat-smoke", "你好"),
    ]
    for session_id, message in cases:
        response = await components.runtime.chat(
            Question(text=message, session_id=session_id)
        )
        model_turns = [
            event.payload
            for event in response.trace
            if event.event_type == "agent_model_completed"
        ]
        rejections = [
            event.payload
            for event in response.trace
            if event.event_type == "tool_call_rejected"
        ]
        tools = [
            event.payload.get("tool")
            for event in response.trace
            if event.event_type == "tool_call_completed"
        ]
        print(
            json.dumps(
                {
                    "question": message,
                    "answer": response.answer.content,
                    "status": response.answer.status.value,
                    "grounded": response.answer.grounded,
                    "sources": [source.source for source in response.answer.sources],
                    "tools": tools,
                    "model_turns": model_turns,
                    "rejections": rejections,
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
