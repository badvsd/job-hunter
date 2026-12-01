"""Opt-in live checks of configured OpenAI-compatible routes; never prints credentials.

Only a synthetic diagnostic prompt is sent. No resume or project contents leave the PC.
Reports distinguish catalog visibility from a successful generation. No config is changed.
"""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time

import httpx


def resolve(value):
    if not isinstance(value, str):
        return ""
    match = re.fullmatch(r"\{env:([^}]+)\}", value)
    return os.environ.get(match[1], "") if match else value


def inventory(root):
    providers = {}
    for filename in ("opencode.json", "opencode.jsonc"):
        path = root / filename
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except ValueError:
            raise SystemExit(f"{filename}: нужен JSONC parser; файл не изменён")
        for name, cfg in data.get("providers", data.get("provider", {})).items():
            prior = providers.get(name, {})
            providers[name] = {**prior, **cfg, "models": {**prior.get("models", {}), **cfg.get("models", {})},
                               "options": {**prior.get("options", {}), **cfg.get("options", {})},
                               "settings": {**prior.get("settings", {}), **cfg.get("settings", {})}}
    return providers


def credential(name, cfg):
    settings = {**cfg.get("options", {}), **cfg.get("settings", {})}
    key = resolve(settings.get("apiKey", ""))
    if key:
        return key
    for env in cfg.get("env", []):
        if os.environ.get(env):
            return os.environ[env]
    # Read only API credentials; OAuth sessions must be checked in their harness.
    auth_path = Path.home() / ".local/share/opencode/auth.json"
    if auth_path.exists():
        try:
            entry = json.loads(auth_path.read_text(encoding="utf-8")).get(name, {})
            if entry.get("type") == "api":
                return entry.get("key", "")
        except (ValueError, OSError):
            pass
    return ""


def response_has_text(data, responses):
    if responses:
        return any(part.get("text") for item in data.get("output", []) if isinstance(item, dict)
                   for part in item.get("content", []) if isinstance(part, dict))
    return bool((data.get("choices") or [{}])[0].get("message", {}).get("content"))


async def audit_provider(name, cfg, repeat, semaphore):
    settings = {**cfg.get("options", {}), **cfg.get("settings", {})}
    base = resolve(settings.get("baseURL", "")).rstrip("/")
    models = cfg.get("models", {})
    report = {"provider": name, "configured_models": len(models), "catalog_status": "not_checked", "models": []}
    if not base or "{" in base:
        report["status"] = "endpoint_unresolved"
        return report
    key = credential(name, cfg)
    report["credential_present"] = bool(key)
    headers = {"Authorization": "Bearer " + key} if key else {}
    async with httpx.AsyncClient(timeout=18.0, follow_redirects=False, trust_env=False) as client:
        try:
            async with semaphore:
                res = await client.get(base + "/models", headers=headers)
            report["catalog_status"] = res.status_code
            data = res.json() if res.status_code == 200 else {}
            catalog = {str(x.get("id")) for x in data.get("data", []) if isinstance(x, dict)}
            report["catalog_count"] = len(catalog)
        except (httpx.HTTPError, ValueError):
            report["catalog_status"] = "transport_or_format_error"
            catalog = set()
        package = cfg.get("package", cfg.get("npm", ""))
        responses = package in ("@ai-sdk/openai", "@opencode/ai/providers/openai", "@opencode/ai/providers/openai/responses")

        async def probe(alias, meta):
            model = meta.get("modelID", meta.get("id", alias))
            entry = {"alias": alias, "model": model, "listed": model in catalog, "attempts": []}
            kind = meta.get("type", "chat")
            if kind != "chat" or any(s in model for s in ("embedding", "decision")):
                return {**entry, "status": "non_chat_not_tested"}
            if meta.get("disabled"):
                return {**entry, "status": "disabled"}
            if not key and not base.startswith(("http://127.0.0.1", "http://localhost")):
                return {**entry, "status": "missing_credentials"}
            if report["catalog_status"] in (401, 403):
                return {**entry, "status": "provider_access_denied"}
            endpoint = "/responses" if responses else "/chat/completions"
            payload = ({"model": model, "input": "Reply READY for a connectivity diagnostic.", "max_output_tokens": 64, "store": False}
                       if responses else {"model": model, "messages": [{"role": "user", "content": "Reply READY for a connectivity diagnostic."}], "max_tokens": 64, "stream": False})
            for _ in range(repeat):
                started = time.monotonic()
                try:
                    async with semaphore:
                        response = await client.post(base + endpoint, headers=headers, json=payload)
                    good = response.status_code == 200 and response_has_text(response.json(), responses)
                    entry["attempts"].append({"http": response.status_code, "text_received": good, "seconds": round(time.monotonic() - started, 2)})
                except (httpx.HTTPError, ValueError, TypeError, AttributeError):
                    entry["attempts"].append({"http": "transport_or_format_error", "text_received": False})
            entry["status"] = "generation_ok" if all(a["text_received"] for a in entry["attempts"]) else "generation_failed"
            return entry

        report["models"] = await asyncio.gather(*(probe(alias, meta) for alias, meta in models.items()))
    return report


async def main(args):
    semaphore = asyncio.Semaphore(3)
    configs = inventory(args.config)
    reports = await asyncio.gather(*(audit_provider(name, cfg, args.repeat, semaphore) for name, cfg in configs.items()))
    out = {"checked_at": datetime.now(timezone.utc).isoformat(), "scope": "configured OpenAI-compatible routes, synthetic text only", "repeat": args.repeat, "providers": reports}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for report in reports:
        statuses = {}
        for model in report["models"]:
            statuses[model["status"]] = statuses.get(model["status"], 0) + 1
        print(report["provider"], "catalog=", report["catalog_status"], statuses or report.get("status"))
    print("Report:", args.output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path.home() / ".config/opencode")
    parser.add_argument("--output", type=Path, default=Path("reports/provider-audit.json"))
    parser.add_argument("--repeat", type=int, choices=(1, 2, 3), default=1)
    asyncio.run(main(parser.parse_args()))
