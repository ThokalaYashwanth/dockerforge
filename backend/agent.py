"""
DockerForge Agent
Analyzes a GitHub repo, generates a Dockerfile via Gemini, builds it,
retries on failure (max 3 attempts), and verifies the container runs.
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import httpx

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")
MODEL = "gemini-1.5-flash"
MAX_BUILD_ATTEMPTS = 3

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{MODEL}:generateContent"
)

# Files that reveal tech stack
SIGNAL_FILES = {
    # Python
    "requirements.txt", "setup.py", "pyproject.toml", "Pipfile", "setup.cfg",
    "manage.py", "app.py", "main.py", "wsgi.py", "asgi.py",
    # Node/JS
    "package.json", "yarn.lock", "package-lock.json", ".nvmrc",
    "next.config.js", "nuxt.config.js", "vite.config.js", "webpack.config.js",
    "server.js", "index.js", "app.js", "index.ts", "app.ts",
    # Go
    "go.mod", "go.sum", "main.go",
    # Rust
    "Cargo.toml", "Cargo.lock",
    # Java/Kotlin
    "pom.xml", "build.gradle", "build.gradle.kts", "gradlew",
    # Ruby
    "Gemfile", "Gemfile.lock", "config.ru",
    # PHP
    "composer.json", "composer.lock", "artisan",
    # .NET
    "Program.cs",
    # Misc
    "Makefile", "Dockerfile", "docker-compose.yml", ".python-version",
}

SKIP_DIRS = {
    "node_modules", "__pycache__", ".git", "venv", "env", ".venv",
    "dist", "build", ".next", ".nuxt", "target", "vendor",
    ".gradle", "bin", "obj", ".idea", ".vscode",
}


class DockerForgeAgent:
    def __init__(self, queue: asyncio.Queue):
        self.queue = queue
        self.temp_dir: Optional[str] = None
        self.image_name: Optional[str] = None

    # ── Emit helpers ──────────────────────────────────────────────────────────

    async def emit(self, event_type: str, **kwargs):
        await self.queue.put({"type": event_type, **kwargs})

    async def log(self, message: str, style: str = "info"):
        await self.emit("log", message=message, style=style)

    # ── Main flow ─────────────────────────────────────────────────────────────

    async def run(self, github_url: str):
        try:
            # Step 1 — Clone
            await self.emit("step", step=1, label="Clone Repository",
                            message=f"Cloning {github_url} …")
            self.temp_dir = tempfile.mkdtemp(prefix="dockerforge_")
            await self._clone(github_url)

            # Step 2 — Scan
            await self.emit("step", step=2, label="Scan Codebase",
                            message="Scanning file structure …")
            structure = self._scan()
            await self.emit("structure", summary=self._summarize(structure))

            # Step 3 — Generate Dockerfile
            await self.emit("step", step=3, label="Generate Dockerfile",
                            message="Asking Gemini to craft a Dockerfile …")
            conversation: list[dict] = []
            dockerfile = await self._generate(structure, conversation)
            self._write_dockerfile(dockerfile)
            await self.emit("dockerfile", content=dockerfile, attempt=1)

            # Step 4 — Build (with retry loop)
            repo_slug = re.sub(r"[^a-z0-9]", "-",
                               github_url.rstrip("/").split("/")[-1].lower())
            self.image_name = f"dockerforge-{repo_slug}"

            build_ok = False
            for attempt in range(1, MAX_BUILD_ATTEMPTS + 1):
                await self.emit("step", step=4, label="Build Docker Image",
                                message=f"Running docker build … (attempt {attempt}/{MAX_BUILD_ATTEMPTS})")

                output, build_ok = await self._build()
                await self.emit("build_result", output=output,
                                success=build_ok, attempt=attempt)

                if build_ok:
                    break

                if attempt < MAX_BUILD_ATTEMPTS:
                    await self.emit("step", step=5, label="Analyse & Retry",
                                   message="Build failed — asking Gemini to fix the error …")
                    dockerfile = await self._fix(conversation, dockerfile, output)
                    if not dockerfile:
                        await self.emit("error",
                                        message="Gemini could not produce a fix.")
                        return
                    self._write_dockerfile(dockerfile)
                    await self.emit("dockerfile", content=dockerfile,
                                    attempt=attempt + 1)

            if not build_ok:
                await self.emit("error",
                                message=f"Build failed after {MAX_BUILD_ATTEMPTS} attempts.")
                return

            # Step 6 — Run & verify
            await self.emit("step", step=6, label="Verify Container",
                            message="Spinning up the container to verify it starts …")
            run_output, run_ok = await self._verify()
            await self.emit("run_result", output=run_output, success=run_ok)

            # Step 7 — Done
            await self.emit("step", step=7, label="Complete",
                            message="DockerForge finished successfully! 🎉")
            await self.emit("done", dockerfile=dockerfile, container_ok=run_ok)

        except Exception as exc:
            await self.emit("error", message=str(exc))
        finally:
            self._cleanup()

    # ── Git clone ─────────────────────────────────────────────────────────────

    async def _clone(self, url: str):
        proc = await asyncio.create_subprocess_exec(
            "git", "clone", "--depth=1", url, self.temp_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        stdout, _ = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"git clone failed:\n{stdout.decode()}")
        await self.log("✓ Repository cloned successfully")

    # ── File structure scan ───────────────────────────────────────────────────

    def _scan(self) -> dict:
        files: list[str] = []
        key_files: dict[str, str] = {}

        for root, dirs, filenames in os.walk(self.temp_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS
                             and not d.startswith("."))
            for name in filenames:
                full = os.path.join(root, name)
                rel = os.path.relpath(full, self.temp_dir)
                files.append(rel)

                if name in SIGNAL_FILES or any(rel.endswith(ext)
                                               for ext in (".csproj", ".sln")):
                    try:
                        content = Path(full).read_text(errors="ignore")[:4000]
                        key_files[rel] = content
                    except Exception:
                        pass

        return {"files": files[:300], "key_files": key_files}

    def _summarize(self, structure: dict) -> str:
        total = len(structure["files"])
        keys = list(structure["key_files"].keys())
        return (f"{total} files found. Key files detected: "
                + (", ".join(keys) if keys else "none"))

    # ── Dockerfile write ──────────────────────────────────────────────────────

    def _write_dockerfile(self, content: str):
        Path(self.temp_dir, "Dockerfile").write_text(content)

    # ── Gemini API ────────────────────────────────────────────────────────────

    async def _call_gemini(self, system: str, conversation: list[dict]) -> Optional[str]:
        """
        conversation is a list of {"role": "user"|"assistant", "content": str}
        Gemini uses roles "user" and "model".
        """
        contents = []
        for msg in conversation:
            gemini_role = "model" if msg["role"] == "assistant" else "user"
            contents.append({
                "role": gemini_role,
                "parts": [{"text": msg["content"]}],
            })

        payload = {
            "system_instruction": {
                "parts": [{"text": system}]
            },
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": 2048,
                "temperature": 0.2,
            },
        }

        async with httpx.AsyncClient(timeout=90) as client:
            resp = await client.post(
                GEMINI_URL,
                params={"key": GOOGLE_API_KEY},
                json=payload,
            )
            data = resp.json()

            if resp.status_code != 200:
                raise RuntimeError(
                    f"Gemini API error {resp.status_code}: {json.dumps(data)}"
                )

            text = (
                data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
            )
            return self._strip_fences(text)

    @staticmethod
    def _strip_fences(text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            inner = lines[1:] if lines[0].startswith("```") else lines
            if inner and inner[-1].strip() == "```":
                inner = inner[:-1]
            text = "\n".join(inner)
        return text.strip()

    # ── Generate ──────────────────────────────────────────────────────────────

    SYSTEM_GENERATE = """\
You are a senior DevOps engineer. Analyse the repository file tree and key file
contents, then output ONLY a production-ready Dockerfile — no explanation,
no markdown fences, just raw Dockerfile syntax.

Guidelines:
• Choose the correct official base image (slim/alpine where possible)
• Install only the needed system packages
• Copy and install dependency files before application code (layer caching)
• Use multi-stage builds for compiled languages
• Set a non-root USER when practical
• EXPOSE the correct port (8000, 3000, 80, etc.) based on the framework
• End with a clear CMD or ENTRYPOINT
"""

    async def _generate(self, structure: dict, conversation: list) -> str:
        file_tree = "\n".join(structure["files"][:150])
        key = json.dumps(structure["key_files"], indent=2, ensure_ascii=False)[:6000]

        user_content = (
            f"Repository file tree:\n{file_tree}\n\n"
            f"Key file contents:\n{key}\n\n"
            "Generate the Dockerfile now."
        )
        conversation.append({"role": "user", "content": user_content})
        result = await self._call_gemini(self.SYSTEM_GENERATE, conversation)
        conversation.append({"role": "assistant", "content": result})
        await self.log("✓ Dockerfile generated by Gemini")
        return result

    # ── Fix ───────────────────────────────────────────────────────────────────

    SYSTEM_FIX = """\
You are a senior DevOps engineer. A Dockerfile failed to build.
Output ONLY the corrected Dockerfile — no explanation, no markdown fences.
"""

    async def _fix(self, conversation: list, current: str, error: str) -> Optional[str]:
        user_content = (
            f"The build failed with this error output (last 3000 chars):\n"
            f"{error[-3000:]}\n\n"
            f"Current Dockerfile:\n{current}\n\n"
            "Output the fixed Dockerfile."
        )
        conversation.append({"role": "user", "content": user_content})
        result = await self._call_gemini(self.SYSTEM_FIX, conversation)
        if result:
            conversation.append({"role": "assistant", "content": result})
            await self.log("✓ Gemini produced a revised Dockerfile")
        return result

    # ── Docker build ──────────────────────────────────────────────────────────

    async def _build(self) -> tuple[str, bool]:
        proc = await asyncio.create_subprocess_exec(
            "docker", "build", "--no-cache", "-t", self.image_name, ".",
            cwd=self.temp_dir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        stdout, _ = await proc.communicate()
        output = stdout.decode(errors="replace")
        success = proc.returncode == 0
        if success:
            await self.log("✓ Docker image built successfully", "success")
        else:
            await self.log("✗ Docker build failed", "error")
        return output, success

    # ── Docker run / verify ───────────────────────────────────────────────────

    async def _verify(self) -> tuple[str, bool]:
        container_name = f"{self.image_name}-verify"

        proc = await asyncio.create_subprocess_exec(
            "docker", "run", "--rm", "-d",
            "--name", container_name,
            "--memory", "512m",
            self.image_name,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            return f"docker run failed:\n{stderr.decode()}", False

        container_id = stdout.decode().strip()
        await asyncio.sleep(4)

        inspect = await asyncio.create_subprocess_exec(
            "docker", "inspect",
            "--format", "{{.State.Status}} {{.State.ExitCode}}",
            container_id,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        i_out, _ = await inspect.communicate()
        inspect_str = i_out.decode().strip()

        logs_proc = await asyncio.create_subprocess_exec(
            "docker", "logs", "--tail", "50", container_id,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        l_out, _ = await logs_proc.communicate()
        logs = l_out.decode(errors="replace")

        await asyncio.create_subprocess_exec(
            "docker", "stop", container_id,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )

        parts = inspect_str.split()
        status = parts[0] if parts else "unknown"
        exit_code = int(parts[1]) if len(parts) > 1 else -1

        ok = status == "running" or (status == "exited" and exit_code == 0)
        summary = f"Container status: {status}  (exit code: {exit_code})\n\nLogs:\n{logs}"
        if ok:
            await self.log("✓ Container started and is healthy", "success")
        else:
            await self.log(f"⚠ Container status: {status} / exit {exit_code}", "warn")
        return summary, ok

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def _cleanup(self):
        if self.temp_dir and os.path.isdir(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        if self.image_name:
            subprocess.run(["docker", "rmi", "-f", self.image_name],
                           capture_output=True)
