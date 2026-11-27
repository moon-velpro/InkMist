#!/usr/bin/env python3
"""Read-only HTTPS/Range/SHA-256 gate for an existing lnkMist release or probe."""
import argparse
import hashlib
import json
import re
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

MAX_BYTES = 5 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, target):
        return None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_url(url):
    parsed = urlsplit(url)
    require(parsed.scheme == "https" and parsed.hostname and not parsed.username
            and not parsed.password and not parsed.query and not parsed.fragment,
            "Use an exact HTTPS file URL without credentials, query or fragment")
    return parsed


def fetch(opener, url, method, records, timeout, byte_range=None):
    headers = {"Accept-Encoding": "identity", "User-Agent": "lnkMist-OTA-Hosting-Check/1"}
    if byte_range is not None:
        headers["Range"] = byte_range
    record = {"method": method, "url": url, "range": byte_range}
    records.append(record)
    try:
        with opener.open(Request(url, headers=headers, method=method), timeout=timeout) as response:
            record.update(status=response.status, final_url=response.geturl(),
                          headers=dict(response.headers.items()))
            require(response.geturl() == url, "URL changed")
            require(response.status == (206 if byte_range else 200), "Unexpected HTTP status")
            require(response.headers.get("Content-Encoding", "identity").lower() == "identity",
                    "Compressed responses are forbidden")
            lengths = response.headers.get_all("Content-Length") or []
            require(len(lengths) == 1 and re.fullmatch(r"[0-9]+", lengths[0]),
                    "Exactly one numeric Content-Length is required")
            length = int(lengths[0])
            require(0 < length <= MAX_BYTES, "Content-Length exceeds application limit or is empty")
            data = b"" if method == "HEAD" else response.read(length + 1)
            record["received_bytes"] = len(data)
            require(method == "HEAD" or len(data) == length, "GET length does not match Content-Length")
            return response.headers, data, length
    except HTTPError as error:
        record.update(status=error.code, headers=dict(error.headers.items()), error=str(error))
        raise ValueError("HTTP error or forbidden redirect: " + str(error.code)) from error
    except (OSError, URLError, ValueError) as error:
        record["error"] = str(error)
        raise


def verify(url, local_file, sidecar_url, records, timeout):
    parsed = check_url(url)
    expected = Path(local_file).read_bytes()
    require(64 <= len(expected) <= MAX_BYTES, "Local reference must be 64 B to 5 MiB")
    digest = hashlib.sha256(expected).hexdigest()
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
    _, _, head_size = fetch(opener, url, "HEAD", records, timeout)
    require(head_size == len(expected), "HEAD Content-Length mismatch")
    _, body, full_size = fetch(opener, url, "GET", records, timeout)
    require(full_size == len(expected), "Full GET Content-Length mismatch")
    require(hashlib.sha256(body).hexdigest() == digest and body == expected,
            "Full GET SHA-256 or bytes mismatch")
    midpoint = len(expected) // 2
    ranges = [("bytes=0-31", 0, 31),
              (f"bytes={midpoint}-{midpoint + 15}", midpoint, midpoint + 15),
              (f"bytes={midpoint}-", midpoint, len(expected) - 1),
              ("bytes=-32", len(expected) - 32, len(expected) - 1)]
    for value, start, end in ranges:
        headers, chunk, length = fetch(opener, url, "GET", records, timeout, value)
        require(headers.get_all("Content-Range") == [f"bytes {start}-{end}/{len(expected)}"],
                "Missing, duplicate or incorrect Content-Range")
        require(length == end - start + 1 and chunk == expected[start:end + 1],
                "Range length or slice mismatch")
    if sidecar_url:
        sidecar = check_url(sidecar_url)
        require((parsed.scheme, parsed.netloc) == (sidecar.scheme, sidecar.netloc),
                "SHA-256 sidecar must use the same origin")
        _, raw, _ = fetch(opener, sidecar_url, "GET", records, timeout)
        fields = raw.decode("ascii").strip().split()
        require(len(fields) in (1, 2) and fields[0].lower() == digest
                and re.fullmatch(r"[0-9a-fA-F]{64}", fields[0]), "SHA-256 sidecar mismatch")
        require(len(fields) == 1 or fields[1].lstrip("*") == parsed.path.rsplit("/", 1)[-1],
                "SHA-256 sidecar filename mismatch")
    return {"bytes": len(expected), "sha256": digest, "range_checks": len(ranges),
            "scope": "Transport only; no firmware approval, manifest signing or device acceptance"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--sidecar-url")
    parser.add_argument("--timeout", type=float, default=25)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    records = []
    result = {"checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "url": args.url, "reference": str(args.file.resolve()), "requests": records}
    try:
        require(0 < args.timeout <= 60, "Timeout must be greater than zero and at most 60 seconds")
        result.update(verify(args.url, args.file, args.sidecar_url, records, args.timeout), status="PASS")
    except Exception as error:
        result.update(status="FAIL", error=f"{type(error).__name__}: {error}")
    encoded = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        require(not args.report.exists(), "Report already exists; use a new evidence filename")
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(encoded)
    print(encoded, end="")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
