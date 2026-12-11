"""Explicit local imports and conflict-checked application of reviewed run changes."""

import difflib
import hashlib
import os
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath

from . import db
from .security import contains_secret
from .service import fail, owner, require

EXCLUDED = {".git", ".data", ".aws", ".ssh", ".codex", ".agents", "venv", ".venv", "node_modules",
            "__pycache__", ".pytest_cache", "dist", "build", ".next", ".idea", ".vscode"}
MAX_BYTES = 2_000_000
MAX_FILE_BYTES = 100_000


def file_hash(content):
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def relative_path(value):
    path = PurePosixPath(value.replace("\\", "/"))
    if (not value or path.is_absolute() or any(p in ("..", ".") or ":" in p for p in path.parts)
            or any(p.casefold() in EXCLUDED or p.endswith((".", " ")) or PureWindowsPath(p).is_reserved() for p in path.parts) or len(path.parts) > 16):
        fail("Path must be a relative project file outside excluded directories", 422)
    name = path.name.lower()
    if (name.startswith(".env") and name != ".env.example") or name.endswith((".pem", ".key", ".p12", ".pfx")):
        fail("Credential files cannot be imported or changed", 422)
    return path.as_posix()


def linked(path):
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024))


def resolve_file(root, relative, *, new=False):
    clean = relative_path(relative)
    root = Path(root).expanduser().absolute()
    if not root.is_dir() or linked(root):
        fail("Project root must be an existing directory without symlinks/junctions", 422)
    # Check every ancestor, including ancestors of the selected root.
    for ancestor in [root, *root.parents]:
        if linked(ancestor):
            fail("Symlink and junction paths are not permitted", 422)
    target = root.joinpath(*PurePosixPath(clean).parts)
    if not target.resolve().is_relative_to(root.resolve()):
        fail("Path escapes the project root", 422)
    for part in [target, *target.parents]:
        if part == root:
            break
        if part.exists() and linked(part):
            fail("Symlink and junction paths are not permitted", 422)
    if not new and not target.is_file():
        fail("Selected project file does not exist", 404)
    return target


class Workspace:
    def __init__(self, database):
        self.database = database

    def inventory(self, actor, pid):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, pid))
        if not project["root"]:
            fail("Set a repository directory in project settings before importing", 422)
        root = Path(project["root"]).expanduser().absolute()
        resolve_file(root, "README.md", new=True)
        files, inspected = [], 0
        for directory, folders, names in os.walk(root, followlinks=False):
            folders[:] = sorted(f for f in folders if f.casefold() not in EXCLUDED and not linked(Path(directory) / f))
            for name in sorted(names):
                inspected += 1
                if inspected > 10000:
                    return {"files": files, "truncated": True}
                path = Path(directory) / name
                try:
                    relative = relative_path(path.relative_to(root).as_posix())
                    if linked(path) or path.stat().st_size > MAX_FILE_BYTES:
                        continue
                    files.append({"path": relative, "bytes": path.stat().st_size})
                except (OSError, ValueError):
                    continue
                except Exception as error:
                    if getattr(error, "status_code", None) == 422:
                        continue
                    raise
                if len(files) >= 2000:
                    return {"files": files, "truncated": True}
        return {"files": files, "truncated": False}

    def import_files(self, actor, pid, data):
        owner(actor)
        with self.database.transaction() as con:
            project = require(db.project(con, pid))
            if not project["root"]:
                fail("Configure a local repository root first", 422)
            files, size, selected_paths = {}, 0, set()
            for requested in data["paths"]:
                path = resolve_file(project["root"], requested)
                identity = os.path.normcase(str(path.resolve()))
                if identity in selected_paths:
                    fail("The same source file was selected more than once", 422)
                selected_paths.add(identity)
                if path.stat().st_size > MAX_FILE_BYTES:
                    fail("Import files must be at most 100 KB each", 422)
                try:
                    raw = path.read_bytes()
                    content = raw.decode("utf-8")
                except (UnicodeDecodeError, OSError):
                    fail("Import accepts readable UTF-8 text files only", 422)
                if b"\x00" in raw or contains_secret(content):
                    fail("Binary or credential-like content was found; remove it before importing", 422)
                size += len(raw)
                if size > MAX_BYTES:
                    fail("An import may contain at most 2 MB", 422)
                files[relative_path(requested)] = content
            task_id = data["task_id"]
            if task_id:
                task = require(db.get(con, pid, "task", task_id))
                if task["state"] in ("done", "aborted"):
                    fail("Choose an open task for import evidence")
            else:
                task = {"id": db.uid(), "title": "Validate imported project context", "description": "Review selected source documents before promoting any claims.",
                        "acceptance": ["Selected source contents reviewed for accuracy and scope"], "dependencies": [], "budget_usd": 0,
                        "spent_usd": 0, "state": "planned", "agent_id": None, "lease_until": None, "created_at": db.now()}
                task_id = task["id"]
                db.put(con, pid, "task", task)
                db.event(con, pid, "owner", "task.created", task)
            record = {"id": db.uid(), "files": files, "hashes": {p: file_hash(c) for p, c in files.items()},
                      "task_id": task_id, "created_at": db.now(), "root": project["root"], "artifact_ids": []}
            for path, content in files.items():
                artifact = {"id": db.uid(), "title": path, "task_id": task_id, "content": content, "reference": path,
                            "content_hash": file_hash(content), "verification": "pending", "acceptance_index": 0,
                            "source_actor": "owner", "created_at": db.now(), "import_id": record["id"]}
                db.put(con, pid, "artifact", artifact)
                db.event(con, pid, "owner", "evidence.submitted", artifact)
                record["artifact_ids"].append(artifact["id"])
            db.put(con, pid, "import", record)
            for claim in db.all_objects(con, pid, "claim"):
                source = db.get(con, pid, "artifact", claim["artifact_id"])
                refs = set(claim.get("file_refs", [])) | ({source["reference"]} if source else set())
                changed = any(path in files and (not source or source["content_hash"] != file_hash(files[path])) for path in refs)
                if changed and claim["verification"] == "verified" and not claim.get("superseded_by"):
                    claim.update(stale=True, stale_reason="A referenced source was reimported with different contents")
                    db.put(con, pid, "claim", claim)
                    db.event(con, pid, "owner", "memory.invalidated", {"claim_id": claim["id"], "import_id": record["id"]})
            db.event(con, pid, "owner", "project.imported", {"import_id": record["id"], "files": record["hashes"], "task_id": task_id})
        return record

    def changes(self, actor, pid, run_id):
        owner(actor)
        with self.database.transaction() as con:
            run = require(db.get(con, pid, "run", run_id))
            before = require(db.get(con, pid, "run_files", run_id))
            if run["state"] not in ("completed", "paused", "failed", "interrupted", "cancelled"):
                fail("Stop the run before reviewing its changes")
            project = require(db.project(con, pid))
            records = []
            for path in sorted(set(before["baseline"]) | set(before["files"])):
                old, new = before["baseline"].get(path), before["files"].get(path)
                if old == new:
                    continue
                target = resolve_file(project["root"], path, new=True)
                current = target.read_bytes().decode("utf-8") if target.is_file() else None
                conflict = current != old
                patch = "".join(difflib.unified_diff((old or "").splitlines(True), (new or "").splitlines(True), fromfile="a/" + path, tofile="b/" + path))
                records.append({"path": path, "before_hash": file_hash(old) if old is not None else None,
                                "after_hash": file_hash(new) if new is not None else None, "conflict": conflict, "patch": patch})
            overlap = []
            paths = {r["path"] for r in records}
            for other in db.all_objects(con, pid, "run_files"):
                if other["id"] == run_id:
                    continue
                changed = {p for p in set(other["baseline"]) | set(other["files"]) if other["baseline"].get(p) != other["files"].get(p)}
                if paths & changed:
                    overlap.append({"run_id": other["id"], "paths": sorted(paths & changed)})
            return {"run_id": run_id, "files": records, "conflicts": sum(r["conflict"] for r in records), "overlapping_runs": overlap,
                    "hash": db.digest({"root": project["root"], "files": records}), "applied": bool(run.get("applied_at"))}

    def apply(self, actor, pid, run_id, preview_hash):
        owner(actor)
        preview = self.changes(actor, pid, run_id)
        if preview["conflicts"] or preview["hash"] != preview_hash:
            fail("Source files changed or the review is stale; resolve conflicts and request a new review")
        with self.database.transaction() as con:
            run = require(db.get(con, pid, "run", run_id))
            task = require(db.get(con, pid, "task", run["task_id"]))
            project = require(db.project(con, pid))
            if run.get("applied_at"):
                fail("Changes were already applied")
            if task["state"] != "done":
                fail("Accept the task's evidence and completion before applying changes")
            snapshots = require(db.get(con, pid, "run_files", run_id))
            written = []
            try:
                for change in preview["files"]:
                    path = change["path"]
                    target = resolve_file(project["root"], path, new=True)
                    old, new = snapshots["baseline"].get(path), snapshots["files"].get(path)
                    current = target.read_bytes().decode("utf-8") if target.is_file() else None
                    if current != old:
                        fail("Source changed during integration; apply aborted")
                    if new is None:
                        target.unlink()
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        temporary = target.with_name(".torus-write-" + db.uid())
                        try:
                            temporary.write_bytes(new.encode("utf-8"))
                            os.replace(temporary, target)
                        finally:
                            temporary.unlink(missing_ok=True)
                    written.append((target, old, new))
                run["applied_at"] = db.now()
                db.put(con, pid, "run", run)
                affected = {c["path"] for c in preview["files"]}
                for claim in db.all_objects(con, pid, "claim"):
                    source = db.get(con, pid, "artifact", claim["artifact_id"])
                    refs = set(claim.get("file_refs", [])) | ({source["reference"]} if source else set())
                    if refs & affected and claim["verification"] == "verified" and not claim.get("superseded_by"):
                        claim.update(stale=True, stale_reason="Referenced files changed after reviewed integration")
                        db.put(con, pid, "claim", claim)
                        db.event(con, pid, "owner", "memory.invalidated", {"claim_id": claim["id"], "run_id": run_id})
                db.event(con, pid, "owner", "run.applied", {"run_id": run_id, "review_hash": preview_hash, "paths": sorted(affected)})
            except BaseException:
                # Do not overwrite edits made by another process during rollback.
                for target, old, new in reversed(written):
                    present = target.read_bytes().decode("utf-8") if target.is_file() else None
                    if present != new:
                        continue
                    if old is None:
                        target.unlink(missing_ok=True)
                    else:
                        target.write_bytes(old.encode("utf-8"))
                raise
        return {"applied": True, "run_id": run_id, "files": len(written)}

    def reconcile(self, actor, pid, aid, data):
        """Record an observed integration outcome without changing any source files."""
        owner(actor)
        with self.database.transaction() as con:
            gate = require(db.get(con, pid, "approval", aid))
            if gate["kind"] != "apply" or gate["state"] not in ("interrupted", "failed"):
                fail("Only interrupted/failed integrations need reconciliation")
            project = require(db.project(con, pid))
            abandoning = data["decision"] == "abandon"
            if not abandoning and gate["payload"].get("root") != project["root"]:
                fail("Repository root changed; reconcile the original directory manually")
            run = require(db.get(con, pid, "run", gate["run_id"]))
            record = require(db.get(con, pid, "run_files", run["id"]))
            applied = data["decision"] == "confirm_applied"
            expected = record["files"] if applied else record["baseline"]
            affected = {p for p in set(record["files"]) | set(record["baseline"]) if record["files"].get(p) != record["baseline"].get(p)}
            for path in affected if not abandoning else ():
                target = resolve_file(project["root"], path, new=True)
                content = target.read_bytes().decode("utf-8") if target.is_file() else None
                if content != expected.get(path):
                    fail("Files do not match this outcome. Inspect and repair the partial integration manually before confirming.")
            if applied or abandoning:
                if applied:
                    run["applied_at"] = run.get("applied_at") or db.now()
                else:
                    run["integration_abandoned"] = True
                db.put(con, pid, "run", run)
                for claim in db.all_objects(con, pid, "claim"):
                    source = db.get(con, pid, "artifact", claim["artifact_id"])
                    refs = set(claim.get("file_refs", [])) | ({source["reference"]} if source else set())
                    if refs & affected and claim["verification"] == "verified" and not claim.get("superseded_by"):
                        claim.update(stale=True, stale_reason="Reconciled or unresolved integration affected referenced files")
                        db.put(con, pid, "claim", claim)
                        db.event(con, pid, "owner", "memory.invalidated", {"claim_id": claim["id"], "run_id": run["id"]})
            elif run.get("applied_at"):
                fail("This run was already recorded as applied; do not erase its historical outcome")
            gate.update(state="abandoned" if abandoning else "reconciled_applied" if applied else "reconciled_rolled_back", reconciliation_note=data["note"], reconciled_at=db.now())
            db.put(con, pid, "approval", gate)
            for incident in db.all_objects(con, pid, "negotiation"):
                if incident.get("approval_id") == aid and incident["state"] == "open":
                    incident.update(state="resolved", resolution=data["note"], resolved_at=db.now(), resolved_by="owner")
                    db.put(con, pid, "negotiation", incident)
            db.event(con, pid, "owner", "integration.reconciled", {"approval_id": aid, **data})
        return {"reconciled": True, "applied": applied, "abandoned": abandoning}
