"""How each command-line tool is configured and started, unattended, inside the sandbox."""
import json
import shutil
import subprocess
from pathlib import Path

URL = "http://127.0.0.1:8080/v1"
CONTEXT = 131072
# Models whose server runs with a larger window (Framework catalogue: qwen4-35b-a3b-q8 raised to 262144 on 2026-12-10).
LARGE_CONTEXT = {"qwen4-": 262144}


def context_for(model: str) -> int:
    return next((n for prefix, n in LARGE_CONTEXT.items() if model.startswith(prefix)), CONTEXT)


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
            # The run is unattended and the sandbox has no network: a web search asks for permission, cannot be
            # answered, and makes OpenCode exit 1 (seen at the end of Flash Next task 7 r1). Deny them outright.
            "permission": {"websearch": "deny", "webfetch": "deny", "codesearch": "deny"},
            "provider": {"local": {
                "npm": "@ai-sdk/openai-compatible",
                "options": {"baseURL": URL, "apiKey": "none", "timeout": False},
                "models": {model: {"tool_call": True, "limit": {"context": context_for(model), "output": reply_cap}}},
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
            "max_input_tokens": context_for(model), "max_output_tokens": reply_cap, "litellm_provider": "openai", "mode": "chat"}}))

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


class ClaudeCode:
    """Claude Code pointed at the local model through the Anthropic-style messages route."""
    name = "claude"
    binary = Path("/opt/claude-code/bin/claude")
    docs = False

    def version(self) -> str:
        return subprocess.run([str(self.binary), "--version"], capture_output=True, text=True,
                              env={"DISABLE_UPDATES": "1", "PATH": "/usr/bin"}).stdout.strip()

    def extra_ro(self) -> list[Path]:
        return [self.binary.parent.parent]

    def setup(self, home: Path, model: str, reply_cap: int, docs: bool = False):
        if docs:
            (home / "mcp.json").write_text(json.dumps({"mcpServers": {"vendor-docs": {
                "type": "http", "url": URL.removesuffix("/v1") + "/mcp",
                "alwaysLoad": True}}}))       # otherwise the tools are deferred and the model has to go looking
        self.docs = docs
        # skip first-run onboarding and any login prompt; nothing here leaves the sandbox
        (home / ".claude.json").write_text(json.dumps({"hasCompletedOnboarding": True, "numStartups": 5,
                                                       "bypassPermissionsModeAccepted": True}))

    def argv(self, model: str, prompt: str, again: bool) -> list[str]:
        env = {"ANTHROPIC_BASE_URL": URL.removesuffix("/v1"), "ANTHROPIC_API_KEY": "none",
               "ANTHROPIC_MODEL": model, "ANTHROPIC_SMALL_FAST_MODEL": model,
               "ANTHROPIC_DEFAULT_OPUS_MODEL": model, "ANTHROPIC_DEFAULT_SONNET_MODEL": model,
               "ANTHROPIC_DEFAULT_HAIKU_MODEL": model, "CLAUDE_CODE_SUBAGENT_MODEL": model,
               "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1", "DISABLE_UPDATES": "1",
               "DISABLE_TELEMETRY": "1", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": str(context_for(model)), "DISABLE_ERROR_REPORTING": "1", "DISABLE_INSTALLATION_CHECKS": "1"}
        return (["/usr/bin/env"] + [f"{k}={v}" for k, v in env.items()]
                + [str(self.binary), "-p", "--dangerously-skip-permissions", "--model", model]
                + (["--mcp-config", "/home/builder/mcp.json", "--strict-mcp-config"] if self.docs else [])
                + (["--continue"] if again else []) + [prompt])


TOOLS = {tool.name: tool for tool in (OpenCode(), Aider(), ClaudeCode())}
