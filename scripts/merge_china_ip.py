#!/usr/bin/env python3
"""Fetch, merge, and publish a canonical China IP CIDR list."""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.error import URLError
from urllib.request import Request, urlopen


SOURCES = [
    {
        "name": "mayaxcn/china-ip-list",
        "url": "https://raw.githubusercontent.com/mayaxcn/china-ip-list/master/chnroute.txt",
    },
    {
        "name": "gaoyifan/china-operator-ip",
        "url": "https://raw.githubusercontent.com/gaoyifan/china-operator-ip/refs/heads/ip-lists/china.txt",
    },
    {
        "name": "17mon/china_ip_list",
        "url": "https://raw.githubusercontent.com/17mon/china_ip_list/refs/heads/master/china_ip_list.txt",
    },
]


@dataclass(frozen=True)
class SourceResult:
    name: str
    url: str
    raw_line_count: int
    network_count: int
    rejected_lines: tuple[str, ...]


def fetch_text(url: str, timeout: int) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": "china-ip-merge/1.0 (+https://github.com/china-ip-merge/merge_china_ip)",
        },
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except URLError as exc:
        raise RuntimeError(f"failed to fetch {url}: {exc}") from exc


def normalize_candidate(line: str) -> str:
    candidate = line.strip()
    for comment_marker in ("#", ";"):
        candidate = candidate.split(comment_marker, 1)[0].strip()
    return candidate


def parse_networks(source: dict[str, str], text: str) -> tuple[list[ipaddress._BaseNetwork], SourceResult]:
    networks: list[ipaddress._BaseNetwork] = []
    rejected: list[str] = []
    raw_lines = text.splitlines()

    for raw_line in raw_lines:
        candidate = normalize_candidate(raw_line)
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            rejected.append(raw_line.strip())

    result = SourceResult(
        name=source["name"],
        url=source["url"],
        raw_line_count=len(raw_lines),
        network_count=len(networks),
        rejected_lines=tuple(rejected),
    )
    return networks, result


def sort_key(network: ipaddress._BaseNetwork) -> tuple[int, int, int]:
    return (network.version, int(network.network_address), network.prefixlen)


def collapse_by_version(networks: Iterable[ipaddress._BaseNetwork]) -> list[ipaddress._BaseNetwork]:
    ipv4 = [network for network in networks if network.version == 4]
    ipv6 = [network for network in networks if network.version == 6]
    collapsed = [
        *ipaddress.collapse_addresses(ipv4),
        *ipaddress.collapse_addresses(ipv6),
    ]
    return sorted(collapsed, key=sort_key)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build_release_notes(generated_at: str, merged: list[ipaddress._BaseNetwork], source_results: list[SourceResult], sha256: str) -> str:
    source_lines = "\n".join(
        f"- {source.name}: {source.network_count} networks from {source.raw_line_count} lines"
        for source in source_results
    )
    return f"""Merged China IP list

Generated at: {generated_at}

Network count: {len(merged)}
SHA256: `{sha256}`

Sources:
{source_lines}
"""


def build_manifest(generated_at: str, merged: list[ipaddress._BaseNetwork], source_results: list[SourceResult], sha256: str) -> dict[str, object]:
    return {
        "generated_at": generated_at,
        "output": {
            "file": "china_ip_list.txt",
            "network_count": len(merged),
            "sha256": sha256,
        },
        "sources": [
            {
                "name": source.name,
                "url": source.url,
                "raw_line_count": source.raw_line_count,
                "network_count": source.network_count,
                "rejected_line_count": len(source.rejected_lines),
                "rejected_lines": list(source.rejected_lines),
            }
            for source in source_results
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge China IP CIDR lists into one canonical union.")
    parser.add_argument("--output", type=Path, default=Path("dist/china_ip_list.txt"))
    parser.add_argument("--manifest", type=Path, default=Path("dist/manifest.json"))
    parser.add_argument("--checksum", type=Path, default=Path("dist/china_ip_list.txt.sha256"))
    parser.add_argument("--release-notes", type=Path, default=Path("dist/release_notes.md"))
    parser.add_argument("--timeout", type=int, default=60)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    all_networks: list[ipaddress._BaseNetwork] = []
    source_results: list[SourceResult] = []

    for source in SOURCES:
        text = fetch_text(source["url"], timeout=args.timeout)
        networks, result = parse_networks(source, text)
        all_networks.extend(networks)
        source_results.append(result)

    merged = collapse_by_version(all_networks)
    output_content = "\n".join(str(network) for network in merged) + "\n"
    sha256 = hashlib.sha256(output_content.encode("utf-8")).hexdigest()
    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    write_text(args.output, output_content)
    write_text(args.checksum, f"{sha256}  {args.output.name}\n")
    write_text(args.manifest, json.dumps(build_manifest(generated_at, merged, source_results, sha256), ensure_ascii=False, indent=2) + "\n")
    write_text(args.release_notes, build_release_notes(generated_at, merged, source_results, sha256))

    rejected_count = sum(len(source.rejected_lines) for source in source_results)
    print(f"merged {sum(source.network_count for source in source_results)} source networks into {len(merged)} networks")
    print(f"wrote {args.output}")
    if rejected_count:
        print(f"ignored {rejected_count} invalid lines; see {args.manifest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
