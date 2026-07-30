#!/usr/bin/env python3
"""Small GitHub publication helper with fail-closed, explicit mutations.

Authentication is read from GITHUB_TOKEN or Git Credential Manager. The token
is held in memory and is never printed. Mutating commands are dry-run unless
--apply is supplied.

Examples:
    python tools/github_publish.py inspect
    python tools/github_publish.py configure-repository --visibility public
    python tools/github_publish.py configure-repository --visibility public --apply
    python tools/github_publish.py enable-pages --apply
    python tools/github_publish.py dispatch --workflow pages.yml --apply
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_REPOSITORY = "tigramaan/wb-umec-mqtt-v3"
API = "https://api.github.com"


def validate_repository(value: str) -> str:
    owner, separator, name = value.partition("/")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
    if (
        not separator
        or not owner
        or not name
        or "/" in name
        or any(character not in allowed for character in owner + name)
    ):
        raise argparse.ArgumentTypeError("repository must be OWNER/NAME")
    return value


def credential_token() -> str:
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        return token
    query = "protocol=https\nhost=github.com\n\n"
    commands = (
        ["git", "credential-manager", "get"],
        ["git", "credential", "fill"],
    )
    for command in commands:
        completed = subprocess.run(
            command,
            input=query,
            text=True,
            capture_output=True,
        )
        if completed.returncode:
            continue
        values = dict(
            line.split("=", 1)
            for line in completed.stdout.splitlines()
            if "=" in line
        )
        if values.get("password"):
            return values["password"]
    raise RuntimeError("GitHub credential is unavailable")


@dataclass
class GitHubClient:
    repository: str
    token: str

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> tuple[int, Any]:
        url = f"{API}{path}"
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "wb-umec-github-publisher",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read()
                return response.status, json.loads(body) if body else None
        except urllib.error.HTTPError as error:
            body = error.read()
            try:
                detail = json.loads(body)
            except json.JSONDecodeError:
                detail = {"message": f"HTTP {error.code}"}
            return error.code, detail

    def download_job_log(self, job_id: int) -> bytes:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        request = urllib.request.Request(
            f"{API}{self.base}/actions/jobs/{job_id}/logs",
            method="GET",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "wb-umec-github-publisher",
            },
        )
        opener = urllib.request.build_opener(NoRedirect)
        try:
            opener.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            if error.code != 302:
                raise RuntimeError(f"GitHub job log HTTP {error.code}") from error
            location = error.headers.get("Location")
        else:
            raise RuntimeError("GitHub job log endpoint did not redirect")
        if not location or not location.startswith("https://"):
            raise RuntimeError("GitHub job log redirect is missing or unsafe")
        unauthenticated = urllib.request.Request(
            location,
            method="GET",
            headers={"User-Agent": "wb-umec-github-publisher"},
        )
        with urllib.request.urlopen(unauthenticated, timeout=60) as response:
            return response.read()

    @property
    def base(self) -> str:
        return f"/repos/{self.repository}"


def checked(status: int, body: Any, expected: set[int]) -> Any:
    if status not in expected:
        message = body.get("message", "GitHub API request failed") if isinstance(body, dict) else str(body)
        raise RuntimeError(f"GitHub API HTTP {status}: {message}")
    return body


def inspect(client: GitHubClient) -> dict[str, Any]:
    status, repository = client.request("GET", client.base)
    checked(status, repository, {200})
    status, pages = client.request("GET", f"{client.base}/pages")
    if status == 404:
        pages = None
    else:
        checked(status, pages, {200})
    status, releases = client.request("GET", f"{client.base}/releases?per_page=20")
    checked(status, releases, {200})
    status, workflows = client.request("GET", f"{client.base}/actions/workflows?per_page=100")
    checked(status, workflows, {200})
    return {
        "repository": client.repository,
        "visibility": repository["visibility"],
        "default_branch": repository["default_branch"],
        "description": repository.get("description"),
        "homepage": repository.get("homepage"),
        "topics": repository.get("topics", []),
        "html_url": repository["html_url"],
        "pages": None
        if pages is None
        else {
            "status": pages.get("status"),
            "html_url": pages.get("html_url"),
            "build_type": pages.get("build_type"),
            "https_enforced": pages.get("https_enforced"),
        },
        "releases": [
            {
                "tag": release["tag_name"],
                "draft": release["draft"],
                "prerelease": release["prerelease"],
                "url": release["html_url"],
                "assets": [
                    {
                        "name": asset["name"],
                        "size": asset["size"],
                        "download_count": asset["download_count"],
                    }
                    for asset in release["assets"]
                ],
            }
            for release in releases
        ],
        "workflows": [
            {
                "name": workflow["name"],
                "path": workflow["path"],
                "state": workflow["state"],
            }
            for workflow in workflows.get("workflows", [])
        ],
    }


def configure_repository(client: GitHubClient, args: argparse.Namespace) -> dict:
    payload = {
        "visibility": args.visibility,
        "description": args.description,
        "homepage": args.homepage,
        "has_issues": True,
    }
    topics = [topic for topic in args.topics.split(",") if topic]
    if not args.apply:
        return {"status": "DRY_RUN", "repository": client.repository, "payload": payload, "topics": topics}
    status, body = client.request("PATCH", client.base, payload)
    checked(status, body, {200})
    status, topic_body = client.request("PUT", f"{client.base}/topics", {"names": topics})
    checked(status, topic_body, {200})
    return {
        "status": "APPLIED",
        "repository": client.repository,
        "visibility": body["visibility"],
        "description": body.get("description"),
        "homepage": body.get("homepage"),
        "topics": topic_body["names"],
    }


def enable_pages(client: GitHubClient, args: argparse.Namespace) -> dict:
    status, current = client.request("GET", f"{client.base}/pages")
    method = "PUT" if status == 200 else "POST"
    if status not in {200, 404}:
        checked(status, current, {200, 404})
    payload = {"build_type": "workflow"}
    if not args.apply:
        return {
            "status": "DRY_RUN",
            "repository": client.repository,
            "method": method,
            "payload": payload,
        }
    status, body = client.request(method, f"{client.base}/pages", payload)
    checked(status, body, {201, 204})
    status, pages = client.request("GET", f"{client.base}/pages")
    checked(status, pages, {200})
    return {
        "status": "APPLIED",
        "html_url": pages.get("html_url"),
        "build_type": pages.get("build_type"),
        "https_enforced": pages.get("https_enforced"),
    }


def dispatch(client: GitHubClient, args: argparse.Namespace) -> dict:
    workflow = urllib.parse.quote(args.workflow, safe="")
    path = f"{client.base}/actions/workflows/{workflow}/dispatches"
    inputs = {}
    for item in args.input:
        key, separator, value = item.partition("=")
        if not separator or not key or not value:
            raise RuntimeError("workflow input must be KEY=VALUE")
        if key in inputs:
            raise RuntimeError(f"duplicate workflow input: {key}")
        inputs[key] = value
    payload = {"ref": args.ref}
    if inputs:
        payload["inputs"] = inputs
    if not args.apply:
        return {
            "status": "DRY_RUN",
            "repository": client.repository,
            "workflow": args.workflow,
            "ref": args.ref,
            "inputs": inputs,
        }
    status, body = client.request("POST", path, payload)
    checked(status, body, {204})
    return {
        "status": "DISPATCHED",
        "repository": client.repository,
        "workflow": args.workflow,
        "ref": args.ref,
        "inputs": inputs,
    }


def runs(client: GitHubClient, args: argparse.Namespace) -> dict:
    workflow = urllib.parse.quote(args.workflow, safe="")
    path = f"{client.base}/actions/workflows/{workflow}/runs?per_page={args.limit}"
    status, body = client.request("GET", path)
    checked(status, body, {200})
    return {
        "repository": client.repository,
        "workflow": args.workflow,
        "runs": [
            {
                "id": run["id"],
                "event": run["event"],
                "head_sha": run["head_sha"],
                "status": run["status"],
                "conclusion": run["conclusion"],
                "html_url": run["html_url"],
                "created_at": run["created_at"],
            }
            for run in body["workflow_runs"]
        ],
    }


def job_log(client: GitHubClient, args: argparse.Namespace) -> dict:
    destination = args.output.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = client.download_job_log(args.job_id)
    destination.write_bytes(payload)
    return {
        "status": "DOWNLOADED",
        "job_id": args.job_id,
        "output": str(destination),
        "size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "credential_values_logged": 0,
    }


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser()
    root.add_argument(
        "--repository",
        type=validate_repository,
        default=DEFAULT_REPOSITORY,
    )
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("inspect")

    configure = commands.add_parser("configure-repository")
    configure.add_argument("--visibility", choices=("private", "public"), required=True)
    configure.add_argument(
        "--description",
        default="Open-source Wiren Board agent for UMEC MQTT Connector Protocol v3",
    )
    configure.add_argument(
        "--homepage",
        default="https://tigramaan.github.io/wb-umec-mqtt-v3/",
    )
    configure.add_argument(
        "--topics",
        default="wiren-board,mqtt,iot,device-flow,mtls,debian,umec",
    )
    configure.add_argument("--apply", action="store_true")

    pages = commands.add_parser("enable-pages")
    pages.add_argument("--apply", action="store_true")

    workflow_dispatch = commands.add_parser("dispatch")
    workflow_dispatch.add_argument("--workflow", required=True)
    workflow_dispatch.add_argument("--ref", default="main")
    workflow_dispatch.add_argument("--input", action="append", default=[])
    workflow_dispatch.add_argument("--apply", action="store_true")

    workflow_runs = commands.add_parser("runs")
    workflow_runs.add_argument("--workflow", required=True)
    workflow_runs.add_argument("--limit", type=int, choices=range(1, 101), default=10)

    log = commands.add_parser("job-log")
    log.add_argument("--job-id", type=int, required=True)
    log.add_argument("--output", type=Path, required=True)
    return root


def main() -> None:
    args = parser().parse_args()
    client = GitHubClient(args.repository, credential_token())
    handlers = {
        "inspect": lambda: inspect(client),
        "configure-repository": lambda: configure_repository(client, args),
        "enable-pages": lambda: enable_pages(client, args),
        "dispatch": lambda: dispatch(client, args),
        "runs": lambda: runs(client, args),
        "job-log": lambda: job_log(client, args),
    }
    try:
        result = handlers[args.command]()
    except Exception as error:
        print(json.dumps({"status": "ERROR", "message": str(error)}), file=sys.stderr)
        raise SystemExit(1) from error
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
