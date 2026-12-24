#!/usr/bin/env python3
"""HTTP contract QA for the local RO-Guofu relay."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_ORIGIN = "http://127.0.0.1:8000"
ALLOWED_CAT = "power"


def get_header(headers, name: str) -> str | None:
    if headers is None:
        return None
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return None


def parse_json(body: bytes):
    text = body.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8787")
    parser.add_argument("--origin", default=DEFAULT_ORIGIN)
    parser.add_argument(
        "--check-rate-limit",
        action="store_true",
        help="expect the relay to be started with RATE_LIMIT_MAX=2 and verify 429/Retry-After",
    )
    args = parser.parse_args()
    base = args.base.rstrip("/")
    origin = args.origin
    run_a = secrets.randbelow(200) + 20
    run_b = secrets.randbelow(200) + 20
    valid_headers = {"X-Forwarded-For": f"198.18.{run_a}.{run_b}"}
    default_headers = {"X-Forwarded-For": f"198.19.{run_a}.{run_b}"}
    rate_headers = {"X-Forwarded-For": f"203.0.113.{run_a}"}

    checks = 0
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if condition:
            print(f"[ok] {name}")
        else:
            print(f"[FAIL] {name}: {detail}")
            failures.append(name)

    def request(method: str, path: str, origin_header: str | None = origin, extra=None):
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; RO-Guofu-QA/1.0)",
        }
        if origin_header:
            headers["Origin"] = origin_header
        if extra:
            headers.update(extra)
        req = Request(base + path, method=method, headers=headers)
        try:
            with urlopen(req, timeout=20) as response:
                return response.status, dict(response.headers), response.read()
        except HTTPError as error:
            return error.code, dict(error.headers), error.read()
        except URLError as error:
            print(f"[FAIL] request {method} {path}: {error}")
            failures.append("request.connection")
            return 0, {}, b""

    status, headers, body = request("OPTIONS", f"/api/rank?cat={ALLOWED_CAT}&job=all")
    data = parse_json(body)
    check("preflight.status_204", status == 204, f"status={status} body={body[:120]!r}")
    check(
        "preflight.cors_headers",
        get_header(headers, "Access-Control-Allow-Origin") == origin
        and "GET" in (get_header(headers, "Access-Control-Allow-Methods") or "")
        and "OPTIONS" in (get_header(headers, "Access-Control-Allow-Methods") or "")
        and "Content-Type" in (get_header(headers, "Access-Control-Allow-Headers") or "")
        and "Origin" in (get_header(headers, "Vary") or ""),
        f"headers={headers}",
    )

    status, headers, body = request("GET", f"/api/rank?cat={ALLOWED_CAT}&job=all", "https://evil.example")
    data = parse_json(body)
    check(
        "disallowed_origin.403_no_acao",
        status == 403
        and get_header(headers, "Access-Control-Allow-Origin") is None
        and isinstance(data, dict) and data.get("error") == "origin_not_allowed",
        f"status={status} data={data} headers={headers}",
    )

    for label, path in (
        ("invalid_category", "/api/rank?cat=not-a-category&job=all"),
        ("invalid_job", "/api/rank?cat=power&job=not-a-job"),
    ):
        status, headers, body = request("GET", path)
        data = parse_json(body)
        check(
            f"{label}.400_json_cors",
            status == 400
            and get_header(headers, "Access-Control-Allow-Origin") == origin
            and isinstance(data, dict) and data.get("error") == "invalid_category_or_job",
            f"status={status} data={data} headers={headers}",
        )

    status, headers, body = request("GET", "/api/auction?type=gear&per=20")
    data = parse_json(body)
    check(
        "unknown_path.404_json",
        status == 404
        and isinstance(data, dict) and data.get("error") == "not_found"
        and get_header(headers, "Access-Control-Allow-Origin") == origin,
        f"status={status} data={data}",
    )

    status, headers, body = request("POST", f"/api/rank?cat={ALLOWED_CAT}&job=all")
    data = parse_json(body)
    check(
        "post.405_allow",
        status == 405
        and "GET" in (get_header(headers, "Allow") or "")
        and "OPTIONS" in (get_header(headers, "Allow") or "")
        and isinstance(data, dict) and data.get("error") == "method_not_allowed",
        f"status={status} data={data} allow={get_header(headers, 'Allow')}",
    )

    status1, headers1, body1 = request(
        "GET", f"/api/rank?cat={ALLOWED_CAT}&job=all&limit=100&ignored=1", extra=valid_headers
    )
    data1 = parse_json(body1)
    fresh_at = get_header(headers1, "X-Relay-Fetched-At")
    check(
        "valid_get.200_shape_and_headers",
        status1 == 200
        and isinstance(data1, dict)
        and isinstance(data1.get("rows"), list) and len(data1["rows"]) > 0
        and isinstance(data1.get("jobs"), list) and len(data1["jobs"]) > 0
        and get_header(headers1, "Access-Control-Allow-Origin") == origin
        and get_header(headers1, "Cache-Control") == "no-store"
        and get_header(headers1, "X-Content-Type-Options") == "nosniff"
        and get_header(headers1, "X-Relay-Cache") in ("MISS", "HIT")
        and bool(fresh_at)
        and all(
            name in (get_header(headers1, "Access-Control-Expose-Headers") or "")
            for name in ("Retry-After", "X-Relay-Cache", "X-Relay-Fetched-At")
        )
        and (data1.get("cat") in (None, ALLOWED_CAT))
        and (data1.get("job") in (None, "all")),
        f"status={status1} headers={headers1} data_keys={list(data1) if isinstance(data1, dict) else data1}",
    )
    row = data1["rows"][0] if isinstance(data1, dict) and data1.get("rows") else {}
    check(
        "valid_get.row_shape",
        all(key in row for key in ("rank", "name", "job", "v"))
        and isinstance(row.get("rank"), int)
        and isinstance(row.get("name"), str)
        and isinstance(row.get("v"), (int, float)),
        f"row={row}",
    )

    status2, headers2, body2 = request(
        "GET", f"/api/rank?cat={ALLOWED_CAT}&job=all", extra=valid_headers
    )
    data2 = parse_json(body2)
    check(
        "cache.hit_same_fetched_at",
        status2 == 200
        and get_header(headers2, "X-Relay-Cache") == "HIT"
        and get_header(headers2, "X-Relay-Fetched-At") == fresh_at
        and data2 == data1,
        f"status={status2} cache={get_header(headers2, 'X-Relay-Cache')} "
        f"fetched_at={get_header(headers2, 'X-Relay-Fetched-At')} first={fresh_at}",
    )

    status3, headers3, body3 = request("GET", "/api/rank?cat=level", extra=default_headers)
    data3 = parse_json(body3)
    check(
        "default_job.all",
        status3 == 200
        and isinstance(data3, dict)
        and (data3.get("job") in (None, "all"))
        and isinstance(data3.get("rows"), list) and len(data3["rows"]) > 0,
        f"status={status3} job={data3.get('job') if isinstance(data3, dict) else data3}",
    )

    if args.check_rate_limit:
        ip_headers = rate_headers
        statuses = []
        for _ in range(3):
            status, headers, body = request(
                "GET", f"/api/rank?cat={ALLOWED_CAT}&job=all", extra=ip_headers
            )
            statuses.append(status)
        data = parse_json(body)
        check(
            "rate_limit.third_request_429",
            statuses == [200, 200, 429]
            and isinstance(data, dict) and data.get("error") == "rate_limited"
            and get_header(headers, "Access-Control-Allow-Origin") == origin
            and (get_header(headers, "Retry-After") or "").isdigit()
            and int(get_header(headers, "Retry-After")) >= 1,
            f"statuses={statuses} data={data} retry={get_header(headers, 'Retry-After')}",
        )

    print(f"QA_RELAY CHECKS={checks} FAILS={len(failures)}")
    if failures:
        print("FAILED: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
