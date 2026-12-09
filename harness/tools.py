"""How each command-line tool is configured and started, unattended, inside the sandbox."""
import json
import shutil
import subprocess
from pathlib import Path

URL = "http://127.0.0.1:8080/v1"
CONTEXT = 131072


class OpenCode:
    name = "opencode"

    def version(self) -> str:
        return subprocess.run(["opencode", "--version"], capture_output=True, text=True).stdout.strip()

    def extra_ro(self) -> list[Path]:
        return []

    def setup(self, home: Path, model: str, reply_cap: int):
        config = home / ".config/opencode/opencode.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps({
            "$schema": "https://opencode.ai/config.json",
            "autoupdate": False,
            "share": "disabled",
            "model": f"local/{model}",
            "provider": {"local": {
                "npm": "@ai-sdk/openai-compatible",
                "options": {"baseURL": URL, "apiKey": "none", "timeout": False},
                "models": {model: {"tool_call": True, "limit": {"context": CONTEXT, "output": reply_cap}}},
            }},
        }, indent=1))

    def argv(self, model: str, prompt: str, again: bool) -> list[str]:
        return (["/usr/bin/opencode", "run", "--standalone", "--auto", "--model", f"local/{model}"]
                + (["--continue"] if again else []) + [prompt])


class Aider:
    name = "aider"

    def __init__(self):
        found = shutil.which("aider")
        self.venv = Path(found).resolve().parent.parent if found else None

    def version(self) -> str:
        return subprocess.run(["aider", "--version"], capture_output=True, text=True).stdout.strip()

    def extra_ro(self) -> list[Path]:
        python = (self.venv / "bin/python").resolve()
        # the interpreter may live outside /usr (uv's managed Pythons)
        outside = [] if python.is_relative_to("/usr") else [python.parent.parent.parent]
        return [self.venv] + outside

    def setup(self, home: Path, model: str, reply_cap: int):
        (home / "model-settings.yml").write_text(json.dumps([{
            "name": f"openai/{model}", # the tasks create new files; with "diff", whole-file replies are silently discarded
            "edit_format": "whole", "use_repo_map": False,
            "extra_params": {"max_tokens": reply_cap, "timeout": 3600}}]))
        (home / "model-metadata.json").write_text(json.dumps({f"openai/{model}": {
            "max_input_tokens": CONTEXT, "max_output_tokens": reply_cap, "litellm_provider": "openai", "mode": "chat"}}))

    def argv(self, model: str, prompt: str, again: bool) -> list[str]:
        return (["/usr/bin/env", f"OPENAI_API_BASE={URL}", "OPENAI_API_KEY=none", "LITELLM_LOCAL_MODEL_COST_MAP=True",
                 str(self.venv / "bin/aider"), "--model", f"openai/{model}",
                 "--model-settings-file", "/home/builder/model-settings.yml",
                 "--model-metadata-file", "/home/builder/model-metadata.json",
                 "--chat-history-file", "/home/builder/chat.md", "--input-history-file", "/home/builder/input.txt",
                 "--no-git", "--yes-always", "--no-analytics", "--no-check-update", "--no-show-model-warnings",
                 "--no-suggest-shell-commands", "--no-detect-urls", "--no-auto-lint", "--no-auto-test",
                 "--no-pretty", "--no-fancy-input", "--map-tokens", "0", "--max-chat-history-tokens", "100000", "--read", "PACKET.md", "--message", prompt]
                + (["--restore-chat-history"] if again else []))


TOOLS = {tool.name: tool for tool in (OpenCode(), Aider())}
