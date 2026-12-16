
"""Kiểm thử HTTP read-only cho API section filtering."""

import argparse
import json
import os
import urllib.parse
import urllib.request


def normalize_api_base(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    if not cleaned.endswith("/api"):
        cleaned += "/api"
    return cleaned


def get_sections(api_base: str, path: str) -> list[dict]:
    url = api_base + path

    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json"},
        method="GET",
    )

    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 200:
            raise AssertionError(
                f"{path}: expected 200, received {response.status}"
            )

        data = json.loads(response.read().decode("utf-8"))

    if not isinstance(data, list):
        raise AssertionError(f"{path}: expected JSON array")

    for row in data:
        if not isinstance(row, dict):
            raise AssertionError(f"{path}: row must be a JSON object")

        if "class_id" not in row or "course_code" not in row:
            raise AssertionError(f"{path}: missing section fields")

        if "remaining" not in row:
            raise AssertionError(f"{path}: missing remaining field")

    return data


def assert_pass(name: str, condition: bool):
    if not condition:
        raise AssertionError(f"FAIL: {name}")

    print(f"PASS: {name}")


def main(base_url: str):
    api_base = normalize_api_base(base_url)
    print("===== COURSEHUB SECTION API TEST =====")

    # 1. Default behavior
    default = get_sections(api_base, "/sections")

    assert_pass(
        "GET /sections returns HTTP 200 and JSON array",
        isinstance(default, list),
    )

    default_again = get_sections(api_base, "/sections")

    assert_pass(
        "Default response ordering is stable",
        [x["class_id"] for x in default]
        == [x["class_id"] for x in default_again],
    )

    print(f"Default sections: {len(default)}")

    # 2. Available sections
    available = get_sections(
        api_base,
        "/sections?available_only=true",
    )

    invalid = [
        row for row in available
        if int(row["remaining"]) <= 0
    ]

    default_ids = {str(row["class_id"]) for row in default}
    available_ids = {str(row["class_id"]) for row in available}

    assert_pass(
        "available_only=true returns only remaining > 0",
        len(invalid) == 0,
    )

    assert_pass(
        "Available sections belong to the default result",
        available_ids.issubset(default_ids),
    )

    print(f"Available sections: {len(available)}")

    # 3. Course code with lowercase and whitespace
    encoded = urllib.parse.urlencode(
        {"course_code": " int2204 "}
    )

    by_course = get_sections(api_base, "/sections?" + encoded)

    wrong_course = [
        row for row in by_course
        if str(row["course_code"]).strip().upper() != "INT2204"
    ]

    assert_pass(
        "course_code trims whitespace and ignores case",
        len(wrong_course) == 0,
    )

    print(f"INT2204 sections: {len(by_course)}")

    # 4. Unknown course should return []
    unknown = get_sections(
        api_base,
        "/sections?course_code=INT9999",
    )

    assert_pass(
        "Unknown course returns HTTP 200 and []",
        unknown == [],
    )

    # 5. Combined filters
    combined = get_sections(
        api_base,
        "/sections?course_code=INT2204&available_only=true",
    )

    invalid_combined = [
        row for row in combined
        if (
            str(row["course_code"]).strip().upper() != "INT2204"
            or int(row["remaining"]) <= 0
        )
    ]

    assert_pass(
        "Combined filters satisfy both conditions",
        len(invalid_combined) == 0,
    )

    print(f"Combined filter results: {len(combined)}")

    print("\nALL SECTION API CHECKS PASSED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="CourseHub read-only section API verification"
    )
    parser.add_argument(
        "--base-url",
        default=os.getenv("COURSEHUB_BASE_URL", "http://127.0.0.1:8081"),
    )
    args = parser.parse_args()
    main(args.base_url)
