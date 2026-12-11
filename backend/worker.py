"""Constant worker program executed only INSIDE the network-disabled runner container.

The controller passes this file as `python3 -I -c <constant code>`. No host commands
or model-provided Python are evaluated by the controller.
"""

import json
import os
from pathlib import Path, PurePosixPath
import signal
import subprocess
import sys
import tempfile

ROOT = Path("/workspace")
DENIED = {".git", ".data", ".aws", ".ssh", ".codex", "node_modules", "venv", ".venv", "__pycache__"}
SKIPPED = []


def target(value):
    path = PurePosixPath(value)
    if not value or "\\" in value or path.is_absolute() or any(p in ("..", ".") or ":" in p or p.casefold() in DENIED for p in path.parts):
        raise ValueError("Invalid workspace path")
    if (path.name.startswith(".env") and path.name != ".env.example") or path.suffix in (".pem", ".key", ".p12", ".pfx"):
        raise ValueError("Credential paths are forbidden")
    resolved = ROOT.joinpath(*path.parts)
    if not resolved.resolve().is_relative_to(ROOT):
        raise ValueError("Path escapes workspace")
    for item in [resolved, *resolved.parents]:
        if item == ROOT:
            break
        if item.is_symlink():
            raise ValueError("Symlinks are forbidden")
    return resolved


def snapshot():
    files, total = {}, 0
    for directory, folders, names in os.walk(ROOT, followlinks=False):
        folders[:] = sorted(f for f in folders if f.casefold() not in DENIED and not (Path(directory) / f).is_symlink())
        for name in sorted(names):
            path = Path(directory) / name
            if path.is_symlink():
                raise ValueError("Snapshot contains symlinks")
            clean = path.relative_to(ROOT).as_posix()
            try:
                file = target(clean)
                if file.stat().st_size > 100000:
                    SKIPPED.append(clean)
                    continue
                content = file.read_text(encoding="utf-8")
            except (UnicodeError, ValueError):
                SKIPPED.append(clean)
                continue
            if "\x00" in content:
                SKIPPED.append(clean)
                continue
            total += len(content.encode())
            if len(files) >= 400 or total > 2000000:
                raise ValueError("Workspace export exceeds 400 files / 2 MB")
            files[clean] = content
    return files


def main(data):
    name, args = data["name"], data.get("arguments", {})
    if name == "seed":
        for path, content in args["files"].items():
            file = target(path)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content, encoding="utf-8")
        return {"files": len(args["files"])}
    if name == "snapshot":
        files = snapshot()
        return {"files": files, "skipped": SKIPPED}
    if name == "list_files":
        return {"files": sorted(snapshot())}
    if name == "read_file":
        file = target(args["path"])
        if file.stat().st_size > 100000:
            raise ValueError("File is larger than 100 KB")
        return {"content": file.read_text(encoding="utf-8")}
    if name == "write_file":
        if len(args["content"].encode()) > 100000:
            raise ValueError("File is larger than 100 KB")
        file = target(args["path"])
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(args["content"], encoding="utf-8")
        return {"written": args["path"]}
    if name == "delete_file":
        target(args["path"]).unlink()
        return {"deleted": args["path"]}
    if name == "run_check":
        index = args["index"]
        commands = data["commands"]
        if type(index) is not int or not 0 <= index < len(commands):
            raise ValueError("Unknown approved check")
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(commands[index], cwd=ROOT, stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
                                       env={"PATH": os.environ["PATH"], "HOME": "/tmp", "PYTHONDONTWRITEBYTECODE": "1", "CI": "1"})
            timed_out = False
            try:
                code = process.wait(timeout=120)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
                timed_out = True
            # Kill descendants left by a check before returning to the model.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            size = output.tell()
            output.seek(max(0, size - 30000))
            return {"index": index, "argv": commands[index], "exit_code": code, "timed_out": timed_out,
                    "output": output.read(30000).decode("utf-8", errors="replace"), "output_truncated": size > 30000}
    raise ValueError("Unknown tool")


try:
    result = main(json.load(sys.stdin))
except Exception as error:
    result = {"error": str(error)[:1000]}
print(json.dumps(result))
