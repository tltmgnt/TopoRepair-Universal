"""Resolve a finite, operator-reviewed artifact catalog; no network or installation."""
import argparse
from graphlib import CycleError
import json
from pathlib import Path
import re

from toporepair import canonical, digest, strict_json, topology

MAX_TRIALS = 10000


def name(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,79}", value)


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"(0|[1-9][0-9]{0,8})(\.(0|[1-9][0-9]{0,8})){2}", value):
        raise ValueError("expected stable numeric major.minor.patch")
    return tuple(map(int, value.split(".")))


def constraints(value, catalog):
    if not isinstance(value, dict) or not set(value) <= set(catalog):
        raise ValueError("unknown dependency or invalid constraints")
    for allowed in value.values():
        if not isinstance(allowed, list) or not allowed or len(allowed) > 128:
            raise ValueError("expected nonempty allowed version list")
        for item in allowed:
            version(item)
        if len(set(allowed)) != len(allowed):
            raise ValueError("duplicate allowed version")
    return {key: set(items) for key, items in value.items()}


def validate(request):
    if not isinstance(request, dict) or set(request) != {"environments", "roots", "catalog"}:
        raise ValueError("unexpected resolver request fields")
    envs, roots, catalog = (request[k] for k in ("environments", "roots", "catalog"))
    if not isinstance(envs, list) or not 1 <= len(envs) <= 12 or not all(name(e) for e in envs) or len(set(envs)) != len(envs):
        raise ValueError("invalid environment matrix")
    if not isinstance(catalog, dict) or not 1 <= len(catalog) <= 40 or not all(name(k) for k in catalog):
        raise ValueError("invalid catalog")
    required = constraints(roots, catalog)
    if not required:
        raise ValueError("at least one root required")
    for releases in catalog.values():
        if not isinstance(releases, dict) or not 1 <= len(releases) <= 128:
            raise ValueError("invalid release catalog")
        for tag, release in releases.items():
            version(tag)
            if not isinstance(release, dict) or set(release) != {"artifacts", "requires"}:
                raise ValueError("invalid release record")
            artifacts = release["artifacts"]
            if not isinstance(artifacts, dict) or not artifacts or not set(artifacts) <= set(envs):
                raise ValueError("invalid artifact coverage")
            if any(not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h) for h in artifacts.values()):
                raise ValueError("invalid SHA-256 artifact digest")
            constraints(release["requires"], catalog)
    return envs, required, catalog


def solve(env, roots, catalog):
    trials = 0

    def search(needed, selected):
        nonlocal trials
        if any(tag not in needed[pkg] for pkg, tag in selected.items()):
            return None
        pending = sorted(set(needed) - set(selected))
        if not pending:
            graph = {pkg: list(catalog[pkg][tag]["requires"]) for pkg, tag in selected.items()}
            try:
                order = topology(graph, list(graph))
            except CycleError:
                return None
            return {"order": order, "pins": {pkg: {"version": selected[pkg],
                    "sha256": catalog[pkg][selected[pkg]]["artifacts"][env]}
                    for pkg in order}}
        pkg = pending[0]
        for tag in sorted(needed[pkg] & set(catalog[pkg]), key=version, reverse=True):
            trials += 1
            if trials > MAX_TRIALS:
                raise ValueError("resolution search budget exceeded")
            release = catalog[pkg][tag]
            if env not in release["artifacts"]:
                continue
            next_needed = {key: set(tags) for key, tags in needed.items()}
            for dep, allowed in release["requires"].items():
                next_needed[dep] = next_needed.get(dep, set(allowed)) & set(allowed)
            if not all(next_needed.values()):
                continue
            result = search(next_needed, {**selected, pkg: tag})
            if result is not None:
                return result
        return None

    result = search(roots, {})
    if result is None:
        raise ValueError(f"no acyclic compatible solution for {env}")
    return result


def resolve(request):
    envs, roots, catalog = validate(request)
    solutions = {env: solve(env, roots, catalog) for env in sorted(envs)}
    report = {"schema": 1, "request_sha256": digest(canonical(request)),
              "environments": solutions, "status": "candidate-review-required",
              "execution_authorized": False,
              "required_validation": ["artifact-provenance", "clean-install", "regression", "security", "independent-review"]}
    return {"report": report, "sha256": digest(canonical(report))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    args = parser.parse_args()
    try:
        with args.request.open("rb") as stream:
            data = stream.read(1048577)
        if len(data) > 1048576:
            raise ValueError("request exceeds 1 MiB")
        print(json.dumps(resolve(strict_json(data)), indent=2))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        parser.exit(1, f"resolution rejected ({type(exc).__name__})\n")


if __name__ == "__main__":
    main()
