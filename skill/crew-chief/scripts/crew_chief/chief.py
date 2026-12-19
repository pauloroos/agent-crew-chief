"""Gate the launcher before every chief invocation, including resumes."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tomllib


def available(config: Path, agent: str, requested: str) -> str | None:
    """A trusted machine-local probe reports concrete routes without fallback."""
    policy = tomllib.loads(config.read_text(encoding="utf-8"))
    combo, probe, allowed = policy["combo"], policy["probe"], policy["models"]
    if not (isinstance(combo, str) and combo.strip() and isinstance(probe, list)
            and probe and all(isinstance(s, str) and s for s in probe)
            and Path(probe[0]).is_absolute() and isinstance(allowed, list)):
        return None
    result = subprocess.run([*probe, combo, agent], capture_output=True, timeout=30, check=True)
    routes = json.loads(result.stdout)
    if not isinstance(routes, list):
        return None
    for model in allowed:
        if not isinstance(model, str) or not model or (requested and requested != model):
            continue
        if model.startswith("-") or model.lower() in ("default", "unknown") or model == combo or not model.isprintable() or any(c.isspace() for c in model):
            continue
        for route in routes:
            if (isinstance(route, dict) and route.get("model") == model
                    and route.get("cost") in ("included", "cheap", "paid")
                    and route.get("fallback") is False):
                return model
    return None


def wait(config: Path, state: Path, agent: str, requested: str) -> str:
    delay = 60
    while True:
        try:
            model = available(config, agent, requested)
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            model = None
        if model:
            state.unlink(missing_ok=True)
            return model
        first = not state.exists()
        pending = {"agent": agent, "requested": requested, "retry_at": int(time.time()) + delay}
        tmp = state.with_suffix(".tmp")
        tmp.write_text(json.dumps(pending), encoding="utf-8")
        tmp.replace(state)
        if first:
            print(f"ACC: no verified chief available. Retrying automatically. Check {config} and {state}",
                  file=sys.stderr, flush=True)
        time.sleep(delay)
        delay = min(900, delay * 2)


if __name__ == "__main__":
    config = Path(os.environ.get("CREW_CHIEF_HOME") or Path.home() / ".crew-chief") / "chief.toml"
    model = wait(config, Path(sys.argv[1]), sys.argv[2], sys.argv[3])
    sys.stdout.buffer.write(model.encode("utf-8"))  # no trailing CR under Git Bash
