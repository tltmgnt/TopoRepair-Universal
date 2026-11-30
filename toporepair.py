"""Offline, provider-neutral repair planning and deterministic text candidates."""
import argparse
from graphlib import TopologicalSorter
import hashlib
import json
import math
from pathlib import Path
import re

ACTIONS = ("resolve-dependencies", "review-api-contract", "review-security",
           "verify-evidence", "reproduce-regression", "review-manually")
PROFILES = {"openai": "responses", "xai": "chat", "anthropic": "messages",
            "google": "gemini", "meta": "chat", "deepseek": "chat",
            "mistral": "chat", "qwen": "chat", "huggingface": "chat",
            "local": "direct"}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_json(value, depth=0):
    """Reject Python-only types, nonfinite numbers and invalid Unicode."""
    if depth > 64:
        raise ValueError("JSON nesting limit exceeded")
    kind = type(value)
    if kind is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("JSON object keys must be strings")
            validate_json(key, depth + 1)
            validate_json(item, depth + 1)
    elif kind is list:
        for item in value:
            validate_json(item, depth + 1)
    elif kind is str:
        value.encode("utf-8", errors="strict")
    elif kind is float:
        if not math.isfinite(value):
            raise ValueError("nonfinite JSON value")
    elif value is not None and kind not in (bool, int):
        raise ValueError("unsupported JSON type")


def canonical(value):
    validate_json(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("nonfinite JSON value")
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="strict")
    if type(text) is not str:
        raise ValueError("JSON input must be UTF-8 text")
    value = json.loads(text, object_pairs_hook=pairs, parse_constant=reject)
    validate_json(value)
    return value


def topology(graph, changed):
    if not isinstance(graph, dict) or not isinstance(changed, list):
        raise ValueError("expected graph object and changed list")
    for name, parents in graph.items():
        if not isinstance(name, str) or not name or not isinstance(parents, list):
            raise ValueError("invalid graph node")
        if any(not isinstance(p, str) or p not in graph for p in parents):
            raise ValueError("unknown prerequisite")
    if any(not isinstance(n, str) or n not in graph for n in changed):
        raise ValueError("unknown changed node")
    order = list(TopologicalSorter({n: sorted(set(graph[n])) for n in sorted(graph)}).static_order())
    affected = set(changed)
    for node in order:
        if affected.intersection(graph[node]):
            affected.add(node)
    return [n for n in order if n in affected]


def classify(log):
    if not isinstance(log, str):
        raise ValueError("diagnostic must be text")
    log = log[-131072:].lower()
    rules = [(r"hash mismatch|do not match the hashes|signature invalid", "verify-evidence"),
             (r"vulnerabilit|cve-\d{4}-\d+|security policy", "review-security"),
             (r"requires-python|no matching distribution|resolutionimpossible", "resolve-dependencies"),
             (r"unexpected keyword argument|response schema|api contract", "review-api-contract"),
             (r"assertionerror|test failed|importerror", "reproduce-regression")]
    return next((action for pattern, action in rules if re.search(pattern, log)), "review-manually")


def proposal(provider, response):
    """Parse a single completed, tool-free response; never execute model output."""
    protocol = PROFILES.get(provider) if isinstance(provider, str) else None
    if protocol is None or not isinstance(response, dict):
        raise ValueError("unsupported provider or response")
    try:
        if protocol == "direct":
            value = response
        elif protocol == "responses":
            if response["status"] != "completed" or len(response["output"]) != 1:
                raise ValueError("incomplete or ambiguous response")
            item = response["output"][0]
            if item["type"] != "message" or item["role"] != "assistant" or item["status"] != "completed" or len(item["content"]) != 1:
                raise ValueError("unexpected message")
            part = item["content"][0]
            if part["type"] != "output_text":
                raise ValueError("nontext response")
            value = strict_json(part["text"])
        elif protocol == "chat":
            if len(response["choices"]) != 1:
                raise ValueError("ambiguous response")
            choice = response["choices"][0]
            msg = choice["message"]
            if choice["finish_reason"] != "stop" or msg["role"] != "assistant" or any(msg.get(k) for k in ("tool_calls", "function_call", "refusal")):
                raise ValueError("incomplete or nontext response")
            value = strict_json(msg["content"])
        elif protocol == "messages":
            if response["stop_reason"] != "end_turn" or response["role"] != "assistant" or len(response["content"]) != 1 or response["content"][0]["type"] != "text":
                raise ValueError("incomplete or nontext response")
            value = strict_json(response["content"][0]["text"])
        else:
            if len(response["candidates"]) != 1:
                raise ValueError("ambiguous response")
            candidate = response["candidates"][0]
            parts = candidate["content"]["parts"]
            if candidate["finishReason"] != "STOP" or len(parts) != 1 or set(parts[0]) != {"text"}:
                raise ValueError("incomplete or nontext response")
            value = strict_json(parts[0]["text"])
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("invalid provider response") from exc
    if not isinstance(value, dict) or set(value) != {"action"} or value["action"] not in ACTIONS:
        raise ValueError("proposal outside allowed actions")
    return value["action"]


def candidate(source, expected_sha256, old, new):
    """Propose one operator-supplied literal replacement in memory, never write it."""
    if not all(isinstance(x, str) for x in (source, expected_sha256, old, new)):
        raise ValueError("expected text inputs")
    start = source.find(old)
    if (digest(source) != expected_sha256 or not old or old == new or start < 0
            or source.find(old, start + 1) >= 0):
        raise ValueError("stale, ambiguous or empty change")
    result = source.replace(old, new, 1)
    return {"source_sha256": expected_sha256, "candidate_sha256": digest(result),
            "candidate_text": result, "status": "unvalidated-review-required"}


def analyze(request):
    if not isinstance(request, dict):
        raise ValueError("expected request object")
    affected = topology(request["graph"], request["changed"])
    action = classify(request.get("diagnostic", ""))
    report = {"schema": 1, "affected": affected, "recommended_action": action,
              "model_suggestion": None, "required_validation": ["regression", "security", "independent-review"],
              "status": "review-required", "execution_authorized": False}
    if "provider" in request or "response" in request:
        report["model_suggestion"] = proposal(request["provider"], request["response"])
    return {"report": report, "sha256": digest(canonical(report))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="Local JSON incident fixture")
    args = parser.parse_args()
    try:
        with args.request.open("rb") as stream:
            data = stream.read(1048577)
        if len(data) > 1048576:
            raise ValueError("request exceeds 1 MiB")
        print(json.dumps(analyze(strict_json(data)), indent=2))
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        parser.exit(1, f"analysis rejected ({type(exc).__name__})\n")


if __name__ == "__main__":
    main()
