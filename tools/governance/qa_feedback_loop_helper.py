#!/usr/bin/env python3
"""Lightweight zero-dependency helper for the 3-round QA -> deliverable -> feedback -> v2 loop.

No crawlers, no new platform, no multi-platform sync. Pure local text/JSON helpers:
1. Validate mandatory trailing components (10s fill-in-the-blank comment hook + single fixed funnel).
2. Render the 3-metric 14-day lightweight tracking card.
3. Convert pasted real user feedback quotes into 1-3 standard QA draft entries + 1-line comment reply.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
from typing import Any

GENERIC_CTA_ONLY_PATTERNS = (
    r"欢迎点赞关注",
    r"欢迎一键三连",
    r"欢迎提建议",
)

FILL_IN_BLANK_HINTS = (
    "评论区",
    "回复",
    "回一句",
    "留言",
    "填空",
    "+",
    "卡在",
    "正在用",
    "补进下一版",
)


def check_trailing_components(
    markdown_text: str,
    expected_funnel: str = "map.mayf3.com/qa",
) -> dict[str, Any]:
    """Check that the draft ends with a 10s fill-in-the-blank hook and the single fixed funnel entry."""
    tail = markdown_text[-900:] if len(markdown_text) > 900 else markdown_text
    issues: list[str] = []

    has_fill_hook = sum(1 for h in FILL_IN_BLANK_HINTS if h in tail) >= 2
    has_generic_only = any(re.search(p, tail) for p in GENERIC_CTA_ONLY_PATTERNS) and not has_fill_hook
    if not has_fill_hook or has_generic_only:
        issues.append("missing_10s_fill_in_blank_comment_hook")

    if expected_funnel and expected_funnel not in tail:
        issues.append(f"missing_single_funnel_entry:{expected_funnel}")

    return {
        "passed": len(issues) == 0,
        "expected_funnel": expected_funnel,
        "issues": issues,
    }


def render_14d_tracking_card(
    topic: str,
    deadline_date: str,
    funnel_entry: str = "map.mayf3.com/qa",
) -> str:
    """Render the minimal 3-metric 14-day tracking card (hard close on deadline, no extension)."""
    return (
        f"# 14 天轻量跟踪卡：{topic}\n\n"
        f"- **到期结案日（不延期）**：`{deadline_date}`\n"
        f"- **单一固定承接入口**：`{funnel_entry}`\n\n"
        f"## 只记 3 个数字（到期填入）\n\n"
        f"| 指标 | 实测值 |\n"
        f"|---|---|\n"
        f"| 1. 本轮我投入的总分钟数 (`human_minutes_spent`) | 待填 |\n"
        f"| 2. 独立使用并回传反馈的人数 (`independent_feedback_users`) | 待填 |\n"
        f"| 3. 用户真实卡点原话 (`real_friction_quotes`) | 待粘贴 1–5 条原话 |\n"
    )


def build_qa_draft_entries(
    feedback_quotes: list[str],
    topic: str,
    date_str: str,
) -> dict[str, Any]:
    """Turn pasted real user feedback quotes into 1-3 standard QA draft entries + 1-line comment reply."""
    cleaned = [q.strip() for q in feedback_quotes if q and q.strip()][:3]
    if not cleaned:
        return {
            "topic": topic,
            "date": date_str,
            "closure_outcome": "zero_feedback_closed",
            "entry_count": 0,
            "entries": [],
            "comment_reply_one_liner": "",
        }

    entries = []
    for idx, quote in enumerate(cleaned, start=1):
        entries.append(
            {
                "id": f"qa-draft-{date_str.replace('-', '')}-{idx:02d}",
                "status": "draft_from_real_feedback",
                "topic": topic,
                "question": quote,
                "source_quote": quote,
                "draft_answer_outline": "待结合本轮 v2 修订补齐 3 行可执行解法与避坑点",
                "created_at": date_str,
            }
        )

    reply = (
        f"感谢大家在评论区的真实反馈！大家集中提到的 {len(entries)} 个高频卡点已补进最新版（v2），"
        f"完整问答与持续更新统一归档在 map.mayf3.com/qa，欢迎继续把卡住的场景甩在评论区。"
    )
    return {
        "topic": topic,
        "qa_draft_entries": entries,
        "comment_reply_one_liner": reply,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Lightweight QA feedback-loop helper")
    parser.add_argument("--check-draft", help="Path to markdown draft to verify trailing hook & funnel")
    parser.add_argument("--funnel", default="map.mayf3.com/qa", help="Expected single fixed funnel entry")
    parser.add_argument("--make-tracking-card", action="store_true", help="Print 14-day 3-metric tracking card")
    parser.add_argument("--topic", default="A7-AI模型与客户端选型一页决策表")
    parser.add_argument("--deadline", default="2027-01-04")
    args = parser.parse_args()

    if args.check_draft:
        txt = pathlib.Path(args.check_draft).read_text(encoding="utf-8")
        res = check_trailing_components(txt, expected_funnel=args.funnel)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["passed"] else 1

    if args.make_tracking_card:
        print(render_14d_tracking_card(args.topic, args.deadline, args.funnel))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
