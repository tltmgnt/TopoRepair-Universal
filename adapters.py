"""Explicit opt-in, one-request advisory adapters. No tools or raw incident data."""
import argparse
import http.client
import json
import os
import re
import ssl

from toporepair import ACTIONS, PROFILES, canonical, digest, proposal, strict_json

MAX_RESPONSE = 262144
MAX_TOKENS = 512
ENDPOINTS = {
    "openai": ("api.openai.com", "/v1/responses", "OPENAI_API_KEY"),
    "xai": ("api.x.ai", "/v1/chat/completions", "XAI_API_KEY"),
    "anthropic": ("api.anthropic.com", "/v1/messages", "ANTHROPIC_API_KEY"),
    "google": ("generativelanguage.googleapis.com", "/v1beta/models/{model}:generateContent", "GEMINI_API_KEY"),
    "deepseek": ("api.deepseek.com", "/chat/completions", "DEEPSEEK_API_KEY"),
    "mistral": ("api.mistral.ai", "/v1/chat/completions", "MISTRAL_API_KEY"),
    "qwen": ("dashscope-intl.aliyuncs.com", "/compatible-mode/v1/chat/completions", "DASHSCOPE_INTL_API_KEY"),
    "huggingface": ("router.huggingface.co", "/v1/chat/completions", "HF_TOKEN"),
}

LIVE_PROVIDERS = frozenset(ENDPOINTS) | {"local"}
HF_ROUTES = ("together", "novita", "deepinfra")


def model_allowed(provider, model):
    if not isinstance(model, str) or len(model) > 192:
        return False
    if provider == "huggingface":
        match = re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*:([a-z0-9-]+)", model)
        return bool(match and match.group(1) in HF_ROUTES)
    if provider == "local":
        return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}(?::[A-Za-z0-9][A-Za-z0-9_.-]{0,63})?", model))
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", model))


def task(category):
    if not isinstance(category, str) or category not in ACTIONS:
        raise ValueError("unknown diagnostic category")
    return ("Select one advisory repair action. Return only a JSON object with key action. "
            "Allowed values: " + ", ".join(ACTIONS) + ". Diagnostic category: " + category + ".")


def request_for(provider, model, category, key):
    if not isinstance(provider, str) or provider not in ENDPOINTS:
        raise ValueError("no built-in live endpoint for provider")
    if not model_allowed(provider, model):
        raise ValueError("explicit approved model ID required")
    if not isinstance(key, str) or not re.fullmatch(r"[!-~]{1,4096}", key):
        raise ValueError("invalid provider credential")
    host, path, _ = ENDPOINTS[provider]
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    prompt = task(category)
    if provider == "openai":
        headers["Authorization"] = "Bearer " + key
        body = {"model": model, "input": prompt, "max_output_tokens": MAX_TOKENS,
                "store": False, "background": False, "stream": False, "tools": []}
    elif provider in ("xai", "deepseek", "mistral", "qwen", "huggingface"):
        headers["Authorization"] = "Bearer " + key
        body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                "max_tokens": MAX_TOKENS, "stream": False}
    elif provider == "anthropic":
        headers.update({"x-api-key": key, "anthropic-version": "2026-10-21"})
        body = {"model": model, "messages": [{"role": "user", "content": prompt}],
                "max_tokens": MAX_TOKENS, "stream": False}
    else:
        headers["x-goog-api-key"] = key
        path = path.format(model=model)
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": MAX_TOKENS, "candidateCount": 1,
                                     "responseMimeType": "application/json"}}
    return host, path, headers, canonical(body).encode("utf-8")


def https_post(host, path, headers, body):
    """One direct TLS connection: no proxy discovery, redirects or retries."""
    fixed_paths = {(h, p) for h, p, _ in ENDPOINTS.values() if "{model}" not in p}
    gemini_path = (host == ENDPOINTS["google"][0] and isinstance(path, str)
                   and re.fullmatch(r"/v1beta/models/[A-Za-z0-9][A-Za-z0-9_.-]{0,127}:generateContent", path))
    if not isinstance(host, str) or not isinstance(path, str) or ((host, path) not in fixed_paths and not gemini_path):
        raise ValueError("unapproved provider destination")
    connection = http.client.HTTPSConnection(host, timeout=30, context=ssl.create_default_context())
    return _post(connection, path, headers, body)


def _post(connection, path, headers, body):
    try:
        connection.request("POST", path, body=body, headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError("provider request rejected")
        if response.getheader("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("non-JSON provider response")
        return response.read(MAX_RESPONSE + 1)
    finally:
        connection.close()


def advisory(provider, model, category, *, allow_live=False, transport=https_post):
    if allow_live is not True:
        raise ValueError("explicit live opt-in required")
    if not isinstance(provider, str) or provider not in ENDPOINTS:
        raise ValueError("no built-in live endpoint for provider")
    key = os.environ.get(ENDPOINTS[provider][2])
    request = request_for(provider, model, category, key)
    try:
        raw = transport(*request)
    except (OSError, http.client.HTTPException, ValueError):
        raise ValueError("provider transport failed") from None
    return _packet(provider, model, category, raw)


def loopback_post(body):
    """Fixed IPv4 loopback, without credentials, proxies or redirects."""
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=30)
    return _post(connection, "/v1/chat/completions",
                 {"Content-Type": "application/json", "Accept": "application/json"}, body)


def local_advisory(model, category, *, allow_local=False, transport=loopback_post):
    if allow_local is not True:
        raise ValueError("explicit local opt-in required")
    if not model_allowed("local", model):
        raise ValueError("invalid local model ID")
    body = canonical({"model": model, "messages": [{"role": "user", "content": task(category)}],
                      "max_tokens": MAX_TOKENS, "stream": False}).encode("utf-8")
    try:
        raw = transport(body)
    except (OSError, http.client.HTTPException, ValueError):
        raise ValueError("local transport failed") from None
    return _packet("local", model, category, raw)


def _packet(provider, model, category, raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE:
        raise ValueError("invalid or oversized provider response")
    try:
        suggestion = proposal("xai" if provider == "local" else provider, strict_json(raw))
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise ValueError("provider response rejected") from None
    report = {"schema": 1, "provider": provider, "model": model,
              "diagnostic_category": category, "suggestion": suggestion,
              "status": "advisory-review-required", "execution_authorized": False}
    return {"report": report, "sha256": digest(canonical(report))}


def offline_profile(provider, response):
    """All ten profiles, including operator-supplied custom/local responses."""
    if provider not in PROFILES:
        raise ValueError("unknown provider profile")
    return proposal(provider, response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=sorted(LIVE_PROVIDERS))
    parser.add_argument("model")
    parser.add_argument("category", choices=ACTIONS)
    consent = parser.add_mutually_exclusive_group()
    consent.add_argument("--allow-live", action="store_true", help="Allow one potentially billable API request")
    consent.add_argument("--allow-local", action="store_true", help="Allow one request to trusted local Ollama")
    args = parser.parse_args()
    try:
        if args.provider == "local":
            packet = local_advisory(args.model, args.category, allow_local=args.allow_local)
        else:
            packet = advisory(args.provider, args.model, args.category, allow_live=args.allow_live)
        print(json.dumps(packet, indent=2))
    except (ValueError, OSError, TypeError):
        parser.exit(1, "advisory request rejected; no repair authorized\n")


if __name__ == "__main__":
    main()
