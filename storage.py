"""Stories storage: local JSON for development, private GitHub repo for durable hosting.

GitHub credentials are used server-side only. The public Streamlit app never displays
unpublished story records; drafts should live in a PRIVATE storage repository.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
from typing import Any
from urllib.parse import quote

import requests

_STORY_ID = re.compile(r"^[a-zA-Z0-9_-]{3,90}$")


class StorageError(RuntimeError):
    """A recoverable storage failure suitable for a UI error message."""


def validate_story_id(story_id: str) -> str:
    if not _STORY_ID.fullmatch(story_id):
        raise StorageError("Invalid story identifier.")
    return story_id


class LocalStore:
    mode = "local"

    def __init__(self, folder: str | Path = "stories") -> None:
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def _path(self, story_id: str) -> Path:
        return self.folder / (validate_story_id(story_id) + ".json")

    def list_stories(self) -> list[dict[str, Any]]:
        result = []
        for path in self.folder.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(record, dict) and isinstance(record.get("id"), str):
                    validate_story_id(record["id"])
                    result.append(record)
            except (ValueError, UnicodeError, StorageError):
                continue
        return sorted(result, key=lambda item: item.get("updated_at", ""), reverse=True)

    def save(self, story: dict[str, Any]) -> None:
        path = self._path(story["id"])
        # Write atomically so an interrupted upload won't corrupt the original.
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(story, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)

    def delete(self, story_id: str) -> None:
        self._path(story_id).unlink(missing_ok=True)

    def check_connection(self) -> None:
        return None


class GitHubStore:
    mode = "github"
    api = "https://api.github.com"

    def __init__(self, repository: str, token: str, branch: str = "main") -> None:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
            raise StorageError("GitHub repository must be formatted as owner/repository.")
        if not token:
            raise StorageError("GitHub token is missing.")
        self.repository = repository
        self.branch = branch
        self.http = requests.Session()
        self.http.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "personal-story-portfolio/1.0",
        })

    def _url(self, path: str = "") -> str:
        return f"{self.api}/repos/{self.repository}" + (f"/contents/{quote(path, safe='/')}" if path else "")

    def _request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        try:
            response = self.http.request(method, url, timeout=25, **kwargs)
        except requests.RequestException as exc:
            raise StorageError("Could not connect to GitHub. Check your network and try again.") from exc
        if response.status_code >= 400 and response.status_code != 404:
            try:
                message = response.json().get("message", "GitHub request failed")
            except ValueError:
                message = "GitHub request failed"
            # Don't leak API details, credentials or private repository contents.
            if response.status_code in (401, 403):
                raise StorageError("GitHub access denied. Check the token, repo access and Contents permissions.")
            if response.status_code == 409:
                raise StorageError("GitHub reported a conflict. Reload the page and retry.")
            raise StorageError(f"GitHub error ({response.status_code}): {str(message)[:140]}")
        return response

    def check_connection(self) -> None:
        response = self._request("GET", self._url())
        if response.status_code == 404:
            raise StorageError("Story repository not found. Check owner/repo and token access.")
        if not response.json().get("private"):
            raise StorageError("The story repository is PUBLIC. Make it private to protect drafts.")

    def _get_file(self, story_id: str) -> dict[str, Any] | None:
        path = f"stories/{validate_story_id(story_id)}.json"
        r = self._request("GET", self._url(path), params={"ref": self.branch})
        if r.status_code == 404:
            return None
        return r.json()

    def list_stories(self) -> list[dict[str, Any]]:
        # We deliberately reject public manuscript repos: drafts must be protected.
        self.check_connection()
        r = self._request("GET", self._url("stories"), params={"ref": self.branch})
        if r.status_code == 404:
            # Nonexistent folder is normal before the first saved story.
            return []
        files = r.json()
        if not isinstance(files, list):
            raise StorageError("The stories path in GitHub must be a folder.")
        result = []
        for entry in files:
            if not entry.get("name", "").endswith(".json") or entry.get("type") != "file":
                continue
            story_id = entry["name"][:-5]
            try:
                validate_story_id(story_id)
            except StorageError:
                continue
            data = self._get_file(story_id)
            if data is None:
                continue
            try:
                encoded = data.get("content", "").replace("\n", "")
                # GitHub omits inline content when stored JSON files exceed 1 MB.
                if data.get("encoding") == "base64" and encoded:
                    raw = base64.b64decode(encoded, validate=True)
                elif data.get("sha"):
                    blob_url = f"{self.api}/repos/{self.repository}/git/blobs/{data['sha']}"
                    blob = self._request("GET", blob_url).json()
                    if blob.get("encoding") != "base64":
                        raise StorageError("GitHub returned an unreadable manuscript format.")
                    raw = base64.b64decode(blob.get("content", ""), validate=True)
                else:
                    raise StorageError("Saved story has no readable content.")
                if len(raw) > 16 * 1024 * 1024:
                    raise StorageError("Saved story is too large to display.")
                record = json.loads(raw.decode("utf-8"))
                if isinstance(record, dict) and record.get("id") == story_id:
                    result.append(record)
            except (ValueError, UnicodeError, base64.binascii.Error, StorageError):
                continue
        return sorted(result, key=lambda item: item.get("updated_at", ""), reverse=True)

    def save(self, story: dict[str, Any]) -> None:
        self.check_connection()
        story_id = validate_story_id(story["id"])
        current = self._get_file(story_id)
        body: dict[str, Any] = {
            "message": f"{'Update' if current else 'Add'} portfolio story: {story['title'][:72]}",
            "content": base64.b64encode(json.dumps(story, ensure_ascii=False, indent=2).encode()).decode(),
            "branch": self.branch,
        }
        if current:
            body["sha"] = current["sha"]
        path = f"stories/{story_id}.json"
        r = self._request("PUT", self._url(path), json=body)
        if r.status_code == 404:
            raise StorageError("Can't save story. Verify repo, branch and Contents: Read/Write permissions.")

    def delete(self, story_id: str) -> None:
        current = self._get_file(story_id)
        if current is None:
            return
        r = self._request("DELETE", self._url(f"stories/{validate_story_id(story_id)}.json"), json={
            "message": f"Delete portfolio story {story_id}",
            "sha": current["sha"], "branch": self.branch,
        })
        if r.status_code == 404:
            raise StorageError("Can't delete story. Check repository permissions.")


def make_store(secrets: dict[str, Any] | Any, folder: str | Path = "stories") -> LocalStore | GitHubStore:
    def get(name: str) -> str:
        try:
            return str(secrets.get(name, "") or os.environ.get(name.upper(), "")).strip()
        except (FileNotFoundError, KeyError):
            return str(os.environ.get(name.upper(), "")).strip()

    repository = get("github_repo")
    token = get("github_token")
    if bool(repository) != bool(token):
        raise StorageError("Set both github_repo and github_token in app secrets to enable cloud storage.")
    if repository and token:
        return GitHubStore(repository, token, branch=get("github_branch") or "main")
    return LocalStore(folder)
