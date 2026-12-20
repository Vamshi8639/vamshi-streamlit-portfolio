"""Owner-only project management interface. Used inside the existing password-protected Writer's Studio."""
from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
import streamlit as st
from project_store import ProjectStore
from storage import StorageError
from uploads import UploadError, make_cover_data


def manage_projects(clear_cache) -> None:
    st.markdown("### Manage my projects")
    st.caption("Add, edit, publish, unpublish or delete your own projects. They appear publicly only after you choose Published.")
    try:
        store = ProjectStore(st.secrets)
        records = store.list_projects()
    except StorageError as exc:
        st.error(str(exc))
        return
    if store.mode == "local":
        st.warning("Temporary Local storage mode. Your uploaded projects may disappear after Streamlit restarts. Set github_repo and github_token in Streamlit Secrets to use your PRIVATE GitHub storage repository.")
    else:
        st.success("Permanent GitHub project storage connected.")
    options = ["__new__"] + [p["id"] for p in records]
    labels = {p["id"]: f"{p.get('title', 'Untitled')} · {p.get('status', 'Draft')}" for p in records}
    chosen = st.selectbox("Select a project", options, format_func=lambda k: "＋ Add new project" if k == "__new__" else labels[k], key="project_to_edit")
    existing = next((p for p in records if p["id"] == chosen), None)
    def value(key, fallback=""):
        return existing.get(key, fallback) if existing else fallback
    with st.form("project_editor"):
        title = st.text_input("Project title *", value=value("title"), max_chars=160)
        a, b = st.columns(2)
        with a:
            category = st.text_input("Project category", value=value("tag"), placeholder="Data Analytics / Research / Design")
        with b:
            status = st.selectbox("Visibility", ["Draft", "Published"], index=1 if value("status") == "Published" else 0)
        description = st.text_area("Short description", value=value("description"), max_chars=1500)
        stack = st.text_input("Tools and technologies (comma separated)", value=", ".join(value("stack", [])))
        problem = st.text_area("Project goal / problem", value=value("problem"))
        process = st.text_area("What I did / approach", value=value("process"))
        outcome = st.text_area("Result / what I learned", value=value("outcome"))
        repo_url = st.text_input("GitHub project link (optional)", value=value("repository_url"))
        demo_url = st.text_input("Demo / live website link (optional)", value=value("demo_url"))
        image = st.file_uploader("Project poster or screenshot (JPG, PNG, WebP)", type=["jpg", "jpeg", "png", "webp"], key="project_poster_" + chosen)
        remove_image = st.checkbox("Remove existing image") if value("cover_base64") else False
        submitted = st.form_submit_button("Save project", type="primary", use_container_width=True)
    if submitted:
        try:
            if len(title.strip()) < 2:
                raise UploadError("Enter a project title of at least two characters.")
            for link in (repo_url.strip(), demo_url.strip()):
                if link and (not link.startswith(("https://", "http://")) or any(c.isspace() for c in link) or len(link) > 2048):
                    raise UploadError("Project links must be valid https:// or http:// URLs without spaces.")
            image_data = "" if remove_image else value("cover_base64")
            if image is not None:
                image_data = make_cover_data(image.name, image.getvalue())
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            record = {
                "id": value("id") or uuid.uuid4().hex,
                "title": title.strip(), "tag": category.strip() or "PROJECT",
                "status": status, "description": description,
                "stack": [s.strip() for s in stack.split(",") if s.strip()][:30],
                "problem": problem, "process": process, "outcome": outcome,
                "repository_url": repo_url.strip(), "demo_url": demo_url.strip(),
                "cover_base64": image_data, "created_at": value("created_at") or now,
                "updated_at": now,
            }
            store.save_project(record)
            clear_cache()
            st.success("Project saved as " + status + ".")
            st.rerun()
        except (StorageError, UploadError) as exc:
            st.error(str(exc))
    st.markdown("### Existing projects")
    if not records:
        st.info("No projects yet. Add your first project using the editor above.")
    for p in records:
        with st.expander(f"{p.get('title','Untitled')} · {p.get('status','Draft')}"):
            st.write(p.get("description", ""))
            st.caption("To edit, choose this project from the selection box above.")
            confirm = st.checkbox("Confirm permanent deletion of this project", key="project_delete_confirm_" + p["id"])
            if st.button("Delete project", disabled=not confirm, key="project_delete_" + p["id"]):
                try:
                    store.delete_project(p["id"])
                    clear_cache()
                    st.rerun()
                except StorageError as exc:
                    st.error(str(exc))
    st.download_button("Download projects backup (.json)",
        json.dumps({"format": "vamshi-project-library", "version": 1, "projects": records}, ensure_ascii=False, indent=2),
        file_name="vamshi-projects-backup.json", mime="application/json")
