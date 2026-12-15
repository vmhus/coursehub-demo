"""Verify public CourseHub demo deployment (HTTPS, cold start, filters, CORS, 403 write guard)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


def _origin_from_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Invalid URL: {url}")
    return f"{parsed.scheme}://{parsed.netloc}"


def _require_https(url: str, *, allow_http: bool, label: str) -> None:
    scheme = urlparse(url).scheme.lower()
    if not allow_http and scheme != "https":
        raise AssertionError(f"{label} must use HTTPS (got {url})")
    if scheme not in {"http", "https"}:
        raise AssertionError(f"{label} must use http/https (got {url})")


def _request(
    url: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> tuple[int, dict[str, str], str]:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"

    req = Request(url, data=data, headers=req_headers, method=method)
    try:
        with urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, resp_headers, body
    except HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        resp_headers = {k.lower(): v for k, v in err.headers.items()}
        return err.code, resp_headers, body


def _wait_for_health(api_base: str, timeout_seconds: int) -> None:
    deadline = time.monotonic() + timeout_seconds
    health_url = f"{api_base}/health"
    attempt = 0
    last_error = "timeout"

    while True:
        attempt += 1
        start = time.monotonic()
        try:
            status, _headers, body = _request(health_url, timeout=15.0)
            elapsed_ms = int((time.monotonic() - start) * 1000)
            if status == 200:
                data = json.loads(body)
                if data == {"status": "ok", "database": "connected"}:
                    print(
                        f"PASS GET /health (HTTP 200, {elapsed_ms} ms, attempt {attempt})"
                    )
                    return
                last_error = f"unexpected /health payload: {data}"
            else:
                last_error = f"HTTP {status}: {body}"
        except (URLError, ValueError, TimeoutError) as exc:
            last_error = str(exc)

        if time.monotonic() >= deadline:
            raise AssertionError(
                f"GET /health failed after {timeout_seconds}s ({attempt} attempts): {last_error}"
            )
        time.sleep(3)


def _get_json(url: str, *, headers: dict[str, str] | None = None) -> tuple[dict[str, str], object]:
    start = time.monotonic()
    status, resp_headers, body = _request(url, headers=headers, timeout=15.0)
    elapsed_ms = int((time.monotonic() - start) * 1000)
    if status != 200:
        raise AssertionError(f"GET {url}: expected HTTP 200, got {status}: {body}")
    return resp_headers, (json.loads(body), elapsed_ms)


def run(api_url: str, frontend_url: str | None, timeout_seconds: int, allow_http: bool) -> None:
    api_base = api_url.strip().rstrip("/")
    _require_https(api_base, allow_http=allow_http, label="API URL")

    frontend_clean = frontend_url.strip().rstrip("/") if frontend_url else ""
    if frontend_clean:
        _require_https(frontend_clean, allow_http=allow_http, label="Frontend URL")

    # 1. Health & cold-start check
    _wait_for_health(api_base, timeout_seconds)

    # 2. Default GET /sections
    _, (sections, ms) = _get_json(f"{api_base}/sections")
    if not isinstance(sections, list):
        raise AssertionError("GET /sections must return a JSON array")
    print(f"PASS GET /sections (HTTP 200, {len(sections)} rows, {ms} ms)")

    # 3. available_only=true
    _, (avail, ms) = _get_json(f"{api_base}/sections?available_only=true")
    if not isinstance(avail, list) or not all(int(row["remaining"]) > 0 for row in avail):
        raise AssertionError("GET /sections?available_only=true returned invalid or full sections")
    print(f"PASS GET /sections?available_only=true (HTTP 200, {len(avail)} rows, {ms} ms)")

    # 4. course_code trimming & case-insensitivity
    q = urlencode({"course_code": " int2204 "})
    _, (by_course, ms) = _get_json(f"{api_base}/sections?{q}")
    if not isinstance(by_course, list) or not all(
        str(row["course_code"]).upper() == "INT2204" for row in by_course
    ):
        raise AssertionError("GET /sections?course_code=%20int2204%20 returned mismatched courses")
    print(f"PASS GET /sections?course_code=%20int2204%20 (HTTP 200, {len(by_course)} rows, {ms} ms)")

    # 5. Unknown course returns [] with 200
    _, (empty, ms) = _get_json(f"{api_base}/sections?course_code=INT9999")
    if empty != []:
        raise AssertionError(f"GET /sections?course_code=INT9999 expected [], got {empty}")
    print(f"PASS GET /sections?course_code=INT9999 (HTTP 200, [], {ms} ms)")

    # 6. Combined filters
    _, (combined, ms) = _get_json(f"{api_base}/sections?course_code=INT2204&available_only=true")
    if not isinstance(combined, list) or not all(
        str(row["course_code"]).upper() == "INT2204" and int(row["remaining"]) > 0
        for row in combined
    ):
        raise AssertionError("Combined filter check failed")
    print(f"PASS GET /sections?course_code=INT2204&available_only=true (HTTP 200, {len(combined)} rows, {ms} ms)")

    # 7. Public read-only write guard checks (POST and DELETE must return 403)
    expected_guard = {"detail": "Public demo: read-only mode"}
    post_status, _, post_body = _request(
        f"{api_base}/enrollments",
        method="POST",
        payload={"student_id": "22000004", "class_section_id": "WEB-01"},
    )
    if post_status != 403 or json.loads(post_body) != expected_guard:
        raise AssertionError(
            f"POST /enrollments must be blocked with 403 in read-only demo (got {post_status}: {post_body})"
        )
    print("PASS POST /enrollments blocked with HTTP 403 (DEMO_READ_ONLY=1)")

    del_status, _, del_body = _request(
        f"{api_base}/enrollments/22000004/WEB-01",
        method="DELETE",
    )
    if del_status != 403 or json.loads(del_body) != expected_guard:
        raise AssertionError(
            f"DELETE /enrollments must be blocked with 403 in read-only demo (got {del_status}: {del_body})"
        )
    print("PASS DELETE /enrollments blocked with HTTP 403 (DEMO_READ_ONLY=1)")

    # 8. Optional Frontend + CORS verification
    if frontend_clean:
        origin = _origin_from_url(frontend_clean)
        cors_headers, _ = _get_json(f"{api_base}/sections", headers={"Origin": origin})
        acao = cors_headers.get("access-control-allow-origin")
        if acao != origin or acao == "*":
            raise AssertionError(
                f"CORS check failed: expected Access-Control-Allow-Origin={origin!r}, got {acao!r}"
            )
        print(f"PASS CORS Access-Control-Allow-Origin matches {origin} (not '*')")

        fe_status, _, fe_html = _request(frontend_clean, headers={"Accept": "text/html"})
        if fe_status != 200 or '<div id="root">' not in fe_html:
            raise AssertionError(f"Frontend check failed for {frontend_clean} (HTTP {fe_status})")
        print(f"PASS GET {frontend_clean} (HTTP 200, React root detected)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify public CourseHub deployment (HTTPS, health, filters, CORS, 403 write guard)"
    )
    parser.add_argument(
        "--api-url",
        default=os.getenv("PUBLIC_API_BASE_URL", ""),
        help="Public API base URL (e.g. https://coursehub-demo-api.onrender.com)",
    )
    parser.add_argument(
        "--frontend-url",
        default=os.getenv("PUBLIC_FRONTEND_URL", ""),
        help="Optional public Frontend URL (e.g. https://vmhus.github.io/coursehub-demo/)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Max seconds to wait for /health cold start (default: 60)",
    )
    parser.add_argument(
        "--allow-http",
        action="store_true",
        help="Allow http:// URLs for local testing of the verifier script",
    )
    args = parser.parse_args()

    if not args.api_url.strip():
        print("FAIL: --api-url or PUBLIC_API_BASE_URL is required", file=sys.stderr)
        return 1

    try:
        run(args.api_url, args.frontend_url or None, args.timeout, args.allow_http)
    except (AssertionError, ValueError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"FAIL public demo verification: {exc}", file=sys.stderr)
        return 1

    print("\nALL PUBLIC DEMO CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
