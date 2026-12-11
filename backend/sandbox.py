"""Docker-only execution with no host repository or credential mounts."""

import json
import shutil
import subprocess
from pathlib import Path


class DockerSandbox:
    def __init__(self, run_id, image):
        self.name = "torus-run-" + run_id
        self.image = image
        self.program = Path(__file__).with_name("worker.py").read_text(encoding="utf-8")
        self.docker = shutil.which("docker")
        if not self.docker:
            raise RuntimeError("Docker CLI is required; host execution is never used as fallback")

    def command(self, arguments, *, payload=None, timeout=20):
        result = subprocess.run([self.docker, *arguments], input=payload, text=True, encoding="utf-8", errors="replace",
                                capture_output=True, timeout=timeout, shell=False,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise RuntimeError("Docker operation failed; check the engine, local runner image, and permissions")
        return result.stdout

    def start(self, files):
        self.command(["image", "inspect", self.image])  # Never pull an unreviewed image implicitly.
        self.command(["run", "--detach", "--name", self.name, "--label", "torus.managed=true", "--network", "none",
                      "--read-only", "--cap-drop=ALL", "--security-opt", "no-new-privileges:true", "--pids-limit", "128",
                      "--memory", "512m", "--cpus", "1", "--user", "10001:10001", "--workdir", "/workspace",
                      "--tmpfs", "/workspace:rw,nosuid,nodev,size=134217728,uid=10001,gid=10001,mode=0700",
                      "--tmpfs", "/tmp:rw,nosuid,nodev,size=67108864,uid=10001,gid=10001,mode=0700",
                      "--entrypoint", "python3", self.image, "-I", "-c", "import time; time.sleep(86400)"], timeout=40)
        seeded = self.execute("seed", {"files": files})
        if "error" in seeded:
            raise RuntimeError("Workspace could not be seeded: " + seeded["error"])

    def execute(self, name, arguments, commands=()):
        output = self.command(["exec", "--interactive", self.name, "python3", "-I", "-c", self.program],
                              payload=json.dumps({"name": name, "arguments": arguments, "commands": commands}), timeout=135)
        return json.loads(output)

    def files(self, protected=()):
        result = self.execute("snapshot", {})
        if "error" in result:
            raise RuntimeError(result["error"])
        if set(result.get("skipped", [])) & set(protected):
            raise RuntimeError("An imported file became binary or oversized; checkpoint export refused")
        return result["files"]

    def stop(self):
        try:
            self.command(["rm", "--force", self.name])
        except (RuntimeError, subprocess.TimeoutExpired):
            pass
