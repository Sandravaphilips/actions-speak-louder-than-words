#!/usr/bin/env python3

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_SUBMISSION_URL = "https://b12.io/apply/submission"
server = os.getenv("GITHUB_SERVER_URL", "https://github.com").strip("/")
repository = os.getenv("GITHUB_REPOSITORY", "").strip("/")


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def required_env(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value

def repository_link():
    if not repository:
        raise ValueError("Missing repository link. Set GITHUB_REPOSITORY.")
    return f"{server}/{repository}"


def action_run_link():
    run_id = os.getenv("GITHUB_RUN_ID", "").strip()
    if not repository or not run_id:
        raise ValueError(
            "Missing action run link. Provide GITHUB_REPOSITORY and GITHUB_RUN_ID."
        )
    return f"{server}/{repository}/actions/runs/{run_id}"


def canonical_payload_bytes(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def build_payload():
    return {
        "timestamp": utc_timestamp(),
        "name": required_env("B12_NAME"),
        "email": required_env("B12_EMAIL"),
        "resume_link": required_env("B12_RESUME_LINK"),
        "repository_link": repository_link(),
        "action_run_link": action_run_link(),
    }


def signature_header_value(raw_body):
    key = required_env("B12_SIGNING_SECRET").encode("utf-8")

    digest = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def submit(raw_body, signature):
    url = os.getenv("B12_SUBMISSION_URL", DEFAULT_SUBMISSION_URL).strip()
    request = urllib.request.Request(
        url=url,
        data=raw_body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Signature-256": signature,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            response_text = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Submission failed ({exc.code}): {error_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Submission failed: {exc.reason}") from exc

    try:
        return json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Response was not valid JSON: {response_text}") from exc


def main():
    try:
        payload = build_payload()
        raw_body = canonical_payload_bytes(payload)
        # signature = signature_header_value(raw_body)
        # response = submit(raw_body, signature)
        # receipt = response.get("receipt")
        print(raw_body)
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
