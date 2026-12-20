"""Password-protected project library backed by the existing private GitHub story repository.

Projects and stories occupy separate folders. Nothing here edits existing stories.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

from storage import StorageError, make_store, validate_story_id


class ProjectStore:
    def __init__(self, secrets: Any):
        self.backend = make_store(secrets)
        self.mode = self.backend.mode
        self.folder = Path("projects")
        if self.mode == "local":
            self.folder.mkdir(parents=True, exist_ok=True)

    def _path(self, project_id: str) -> Path:
        return self.folder / (validate_story_id(project_id) + ".json")

    def _remote_file(self, project_id: str) -> dict[str, Any] | None:
        response = self.backend._request(
            "GET", self.backend._url(f"projects/{validate_story_id(project_id)}.json"),
            params={"ref": self.backend.branch},
        )
        if response.status_code == 404:
            return None
        return response.json()

    def list_projects(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        if self.mode == "local":
            for path in self.folder.glob("*.json"):
                try:
                    record = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(record, dict) and isinstance(record.get("id"), str):
                        validate_story_id(record["id"])
                        result.append(record)
                except (ValueError, UnicodeError, StorageError, OSError):
                    continue
        else:
            self.backend.check_connection()
            response = self.backend._request(
                "GET", self.backend._url("projects"),
                params={"ref": self.backend.branch},
            )
            if response.status_code == 404:
                return []
            entries = response.json()
            if not isinstance(entries, list):
                raise StorageError("Projects path in GitHub must be a folder.")
            for entry in entries:
                if entry.get("type") != "file" or not entry.get("name", "").endswith(".json"):
                    continue
                project_id = entry["name"][:-5]
                try:
                    validate_story_id(project_id)
                    item = self._remote_file(project_id)
                    if not item:
                        continue
                    encoded = (item.get("content") or "").replace("\n", "")
                    if item.get("encoding") == "base64" and encoded:
                        raw = base64.b64decode(encoded, validate=True)
                    elif item.get("sha"):
                        blob_url = (f"{self.backend.api}/repos/{self.backend.repository}"
                                    f"/git/blobs/{item['sha']}")
                        blob = self.backend._request("GET", blob_url).json()
                        if blob.get("encoding") != "base64":
                            continue
                        raw = base64.b64decode(blob.get("content", ""), validate=True)
                    else:
                        continue
                    if len(raw) > 16 * 1024 * 1024:
                        continue
                    record = json.loads(raw.decode("utf-8"))
                    if isinstance(record, dict) and record.get("id") == project_id:
                        result.append(record)
                except (ValueError, UnicodeError, StorageError, KeyError):
                    continue
        return sorted(result, key=lambda x: str(x.get("updated_at", "")), reverse=True)

    def save_project(self, project: dict[str, Any]) -> None:
        project_id = validate_story_id(project["id"])
        data = json.dumps(project, ensure_ascii=False, indent=2).encode("utf-8")
        if len(data) > 12 * 1024 * 1024:
            raise StorageError("Project is too large; use a smaller image.")
        if self.mode == "local":
            dest = self._path(project_id)
            temp = dest.with_suffix(".tmp")
            temp.write_bytes(data)
            os.replace(temp, dest)
            return
        self.backend.check_connection()
        current = self._remote_file(project_id)
        payload: dict[str, Any] = {
            "message": f"{'Update' if current else 'Add'} portfolio project: {project['title'][:65]}",
            "content": base64.b64encode(data).decode("ascii"),
            "branch": self.backend.branch,
        }
        if current:
            payload["sha"] = current["sha"]
        result = self.backend._request(
            "PUT", self.backend._url(f"projects/{project_id}.json"), json=payload,
        )
        if result.status_code == 404:
            raise StorageError("Could not save project. Check GitHub branch and Contents write permission.")

    def delete_project(self, project_id: str) -> None:
        project_id = validate_story_id(project_id)
        if self.mode == "local":
            self._path(project_id).unlink(missing_ok=True)
            return
        self.backend.check_connection()
        current = self._remote_file(project_id)
        if not current:
            return
        response = self.backend._request(
            "DELETE", self.backend._url(f"projects/{project_id}.json"),
            json={"message": f"Delete portfolio project {project_id}",
                  "sha": current["sha"], "branch": self.backend.branch},
        )
        if response.status_code == 404:
            raise StorageError("Could not delete project. Check repository permissions.")
