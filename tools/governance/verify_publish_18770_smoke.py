#!/usr/bin/env python3
"""Controlled NON_BUSINESS_TEST smoke verifier for publish (18770), wf-observer (8795),
and personal-workbench (18768).

Safety guarantees:
- Reads `/Users/yanfenma/workspace/project/publish/var/api-token` silently at runtime;
  NEVER prints, logs, or echoes token values.
- Only sends clearly marked `NON_BUSINESS_TEST` payloads.
- Verifies `build-article` -> `validate` -> unapproved schedule MUST return HTTP 409
  (`APPROVAL_REQUIRED`). NEVER calls approval or external publishing endpoints.
- Queries `8795 /api/circuit-breaker` and `18768 /api/human-cockpit/inbox` read-only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_TOKEN_PATH = Path("/Users/yanfenma/workspace/project/publish/var/api-token")


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 10,
) -> tuple[int, Any]:
    hdrs = {"Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, {"raw": raw[:300]}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw[:300]}
    except Exception as exc:
        return 0, {"error": type(exc).__name__, "detail": str(exc)[:200]}


def read_token_silently(token_path: Path) -> str:
    env_tok = os.environ.get("PUBLISH_API_TOKEN", "").strip()
    if env_tok:
        return env_tok
    if token_path.is_file():
        return token_path.read_text(encoding="utf-8").strip()
    return ""


def build_smoke_article_payload(ts: int | None = None) -> dict[str, Any]:
    stamp = ts if ts is not None else int(time.time())
    return {
        "articleId": f"NON_BUSINESS_TEST_smoke_{stamp}",
        "title": f"[NON_BUSINESS_TEST] 18770 鉴权与门禁冒烟验证 {stamp}",
        "markdown": "# NON_BUSINESS_TEST\n\n本条目仅用于验证本地 18770 建包、校验与 409 人工审批门禁，绝不外发。",
        "workflow_instance_id": f"non-business-test-smoke-{stamp}",
        "root_source_id": f"smoke-article-{stamp}",
        "platforms": ["wechat"],
        "metadata": {"non_business_test": True, "source": "verify_publish_18770_smoke"},
    }


def run_live_smoke(token_path: Path = DEFAULT_TOKEN_PATH) -> dict[str, Any]:
    report: dict[str, Any] = {
        "non_business_test": True,
        "publish_18770": {},
        "observer_8795_circuit_breaker": {},
        "personal_18768_human_cockpit": {},
    }

    token = read_token_silently(token_path)
    if not token:
        report["publish_18770"] = {"ok": False, "error": "token_file_missing_or_empty"}
    else:
        auth_headers = {"X-Distribution-Token": token}
        base = "http://127.0.0.1:18770"

        # 1. Build article package (NON_BUSINESS_TEST)
        st_build, body_build = _http_json(
            f"{base}/api/releases/build-article",
            method="POST",
            payload=build_smoke_article_payload(),
            headers=auth_headers,
        )
        release_id = None
        if isinstance(body_build, dict):
            release_id = (
                body_build.get("releaseId")
                or body_build.get("release_id")
                or body_build.get("id")
                or (body_build.get("release") or {}).get("id")
            )

        # 2. Validate package if created
        st_val, body_val = (None, None)
        st_sched, body_sched = (None, None)
        if release_id:
            st_val, body_val = _http_json(
                f"{base}/api/releases/{release_id}/validate",
                method="GET",
                headers=auth_headers,
            )
            # 3. Intentionally attempt unapproved schedule to prove 409 gate holds
            st_sched, body_sched = _http_json(
                f"{base}/api/releases/{release_id}/schedule",
                method="POST",
                payload={"scheduledAt": "2099-01-01T00:00:00Z"},
                headers=auth_headers,
            )

        report["publish_18770"] = {
            "build_status": st_build,
            "zero_401": st_build != 401 and st_val != 401,
            "release_id": release_id,
            "validate_status": st_val,
            "unapproved_schedule_status": st_sched,
            "approval_gate_409_held": st_sched == 409,
            "ok": (st_build in (200, 201)) and (st_val == 200) and (st_sched == 409),
        }
        if isinstance(body_sched, dict) and body_sched.get("code"):
            report["publish_18770"]["schedule_code"] = body_sched.get("code")

    # 4. Read-only check wf-observer 8795 /api/circuit-breaker
    st_cb, body_cb = _http_json("http://127.0.0.1:8795/api/circuit-breaker", method="GET")
    report["observer_8795_circuit_breaker"] = {
        "status": st_cb,
        "reachable": st_cb == 200,
        "summary": body_cb if st_cb == 200 else {"error": body_cb},
    }

    # 5. Read-only check personal-workbench 18768 /api/human-cockpit/inbox
    st_hc, body_hc = _http_json("http://127.0.0.1:18768/api/human-cockpit/inbox", method="GET")
    report["personal_18768_human_cockpit"] = {
        "status": st_hc,
        "reachable": st_hc in (200, 401, 403),
        "note": "ok" if st_hc == 200 else "requires_broker_scope_or_restart",
    }

    return report


def run_self_test() -> dict[str, Any]:
    p = build_smoke_article_payload(ts=1766239200)
    assert p["articleId"].startswith("NON_BUSINESS_TEST_")
    assert p["metadata"]["non_business_test"] is True
    assert "NON_BUSINESS_TEST" in p["title"]
    return {"self_test": "PASS", "sample_article_id": p["articleId"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Controlled 18770/8795/18768 smoke verifier")
    parser.add_argument("--self-test", action="store_true", help="Run offline self-test only")
    parser.add_argument("--token-path", default=str(DEFAULT_TOKEN_PATH))
    args = parser.parse_args(argv)

    if args.self_test:
        print(json.dumps(run_self_test(), ensure_ascii=False, indent=2))
        return 0

    result = run_live_smoke(Path(args.token_path))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["publish_18770"].get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
