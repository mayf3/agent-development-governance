#!/usr/bin/env python3
"""Check local repository boundaries without changing the checkout or its ratchet."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import stat

CONFIG = ".agents/local/repository-boundary.json"
LISTS = ("owns", "non_goals", "forbidden_patterns", "scan_paths")
REQUIRED = {*LISTS, "schema_version", "layer", "legacy_ratchet"}
OPTIONAL = {"ignore_dirs"}
FIELDS = ("path", "pattern", "line_sha256", "count")


class InvalidBoundary(ValueError):
    """A safe diagnostic without local roots or raw source text."""


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "REQUIRED_GATE_FAILURE: invalid arguments, see --help\n")


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidBoundary("duplicate JSON key")
    return result


def parts(name):
    if not isinstance(name, str) or not name.strip() or re.search(r"[\\:\x00-\x1f]", name):
        raise InvalidBoundary("invalid relative path")
    names = name.removesuffix("/").split("/")
    if any(part.lower() in ("", ".", "..", ".git") for part in names):
        raise InvalidBoundary("invalid relative path")
    return names


def locate(root, name, optional=False):
    path = root
    for part in parts(name):
        path /= part
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            if optional:
                return None
            raise
        if stat.S_ISLNK(mode):
            raise InvalidBoundary("symlink in boundary scope")
    if name.endswith("/") and not stat.S_ISDIR(mode):
        raise InvalidBoundary(f"expected a directory: {name}")
    return path


def validate(config, trusted=None):
    if not isinstance(config, dict) or not (REQUIRED <= set(config) <= REQUIRED | OPTIONAL):
        raise InvalidBoundary("missing or unexpected boundary fields")
    for key, allowed in (("schema_version", (1,)), ("layer", range(4))):
        if type(config[key]) is not int or config[key] not in allowed:
            raise InvalidBoundary(f"invalid {key}")
    for key in LISTS:
        items = config[key]
        if not isinstance(items, list) or not items or not all(isinstance(s, str) and s.strip() for s in items):
            raise InvalidBoundary(f"{key} must contain nonblank strings")
        if len(set(items)) != len(items):
            raise InvalidBoundary(f"duplicate entry in {key}")
    ignored = config.get("ignore_dirs", [])
    if (not isinstance(ignored, list)
            or not all(isinstance(s, str) and not s.endswith("/") and len(parts(s)) == 1 for s in ignored)
            or len(set(ignored)) != len(ignored)):
        raise InvalidBoundary("ignore_dirs must contain unique single-segment names")
    # Never run a candidate-supplied regex in a comparison against an adopted policy.
    if trusted is not None:
        for key in ("layer", "owns", "non_goals", "forbidden_patterns"):
            if config[key] != trusted[key]:
                raise InvalidBoundary(f"cannot change {key} in a ratchet check")
        if not set(trusted["scan_paths"]).issubset(config["scan_paths"]):
            raise InvalidBoundary("cannot narrow scan_paths in a ratchet check")
        if not set(ignored).issubset(trusted.get("ignore_dirs", ())):
            raise InvalidBoundary("cannot expand ignore_dirs in a ratchet check")
    rules = {s: re.compile(s) for s in config["forbidden_patterns"]}
    if any(rule.search("") for rule in rules.values()):
        raise InvalidBoundary("forbidden_patterns must consume text")
    if not isinstance(config["legacy_ratchet"], list):
        raise InvalidBoundary("legacy_ratchet must be an array")
    debt = {}
    for row in config["legacy_ratchet"]:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise InvalidBoundary("invalid legacy_ratchet fields")
        path, pattern, digest, count = (row[key] for key in FIELDS)
        parts(path)
        key = (path, pattern, digest)
        if (path.endswith("/") or type(count) is not int or count < 1
                or not isinstance(pattern, str) or pattern not in rules
                or not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)
                or key in debt):
            raise InvalidBoundary("invalid or duplicate legacy_ratchet entry")
        debt[key] = count
    return rules, debt, set(ignored)


def files(path, ignored):
    mode = path.lstat().st_mode
    if stat.S_ISREG(mode):
        yield path
    elif stat.S_ISDIR(mode):
        for child in sorted(path.iterdir()):
            parts(child.name)
            if child.is_symlink():
                raise InvalidBoundary("symlink in boundary scope")
            if child.name in ignored:
                continue
            yield from files(child, ignored)
    else:
        raise InvalidBoundary("expected regular file or directory")


def matches(path, root, rules):
    name = path.relative_to(root).as_posix()
    with path.open(encoding="utf-8") as source:
        for line, text in enumerate(source, 1):
            if "\x00" in text:
                raise InvalidBoundary(f"expected UTF-8 text at {name}:{line}")
            text = text.removesuffix("\n")
            digest = None
            for pattern, rule in rules.items():
                for match in rule.finditer(text):
                    if not match[0]:
                        raise InvalidBoundary(f"empty match at {name}:{line}")
                    if digest is None:
                        digest = sha256(text.encode("utf-8")).hexdigest()
                    yield (name, pattern, digest), (line, match.start() + 1)


def scan(root, config, rules, ignored):
    targets = {locate(root, name) for name in config["scan_paths"]}
    specs = locate(root, "docs/specs/", optional=True)
    if specs is not None:
        targets.add(specs)
    paths = {path for target in sorted(targets) for path in files(target, ignored)}
    if not paths:
        raise InvalidBoundary("empty boundary scope")
    if root / CONFIG in paths:
        raise InvalidBoundary("do not scan the boundary declaration itself")
    hits = defaultdict(list)
    for path in sorted(paths):
        for key, coord in matches(path, root, rules):
            hits[key].append(coord)
    return dict(hits), len(paths)


def read(root, trusted=None):
    if root.is_symlink() or not root.is_dir():
        raise InvalidBoundary("missing repository")
    path = locate(root, CONFIG, optional=True)
    if path is None:
        return None
    if not path.is_file():
        raise InvalidBoundary("expected regular file")
    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    rules, debt, ignored = validate(config, trusted)
    hits, count = scan(root, config, rules, ignored)
    return config, debt, hits, count


def check(repo, base, require_boundary, inventory):
    trusted = None
    if base is not None:
        if repo.samefile(base):
            raise InvalidBoundary("--base must be a separate trusted checkout")
        previous = read(base)
        if previous is None:
            raise InvalidBoundary("expected an adopted boundary in --base")
        trusted, registered, observed, _ = previous
    current = read(repo, trusted)
    if current is None:
        if require_boundary or base is not None or inventory:
            raise InvalidBoundary("missing boundary declaration")
        print(f"SKIP: no {CONFIG}")
        return 0
    config, debt, hits, count = current
    if inventory:
        print(json.dumps([dict(zip(FIELDS, (*key, len(coords)))) for key, coords in sorted(hits.items())],
                         indent=2, ensure_ascii=False))
        return 0
    allowed = dict(debt)
    added = False
    if base is not None:
        for key, reg in sorted(debt.items()):
            extra = reg - registered.get(key, 0)
            if extra > 0:
                idx = config["forbidden_patterns"].index(key[1])
                print(f"{key[0]}: ADDED EXCEPTION forbidden_patterns[{idx}] (+{extra})")
                added = True
        allowed = {k: cap for k in debt
                   if (cap := min(debt[k], registered.get(k, 0), len(observed.get(k, ())))) > 0}
    legacy_total = new_total = resolved_total = 0
    for key, coords in sorted(hits.items()):
        cap = allowed.get(key, 0)
        legacy_total += min(len(coords), cap)
        idx = config["forbidden_patterns"].index(key[1])
        for line, col in coords[cap:]:
            print(f"{key[0]}:{line}:{col}: NEW forbidden_patterns[{idx}]")
            new_total += 1
    for key, reg in sorted(debt.items()):
        actual = len(hits.get(key, ()))
        if reg > actual:
            idx = config["forbidden_patterns"].index(key[1])
            print(f"{key[0]}: RESOLVED forbidden_patterns[{idx}] (registered={reg} actual={actual}, reduce legacy_ratchet)")
            resolved_total += reg - actual
    failed = bool(new_total or added or (resolved_total and (base is not None or require_boundary)))
    print(f"{'BOUNDARY_VIOLATION' if failed else 'OK'} files={count} legacy={legacy_total} new={new_total} resolved={resolved_total}")
    return int(failed)


def main():
    parser = Arguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("repo", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--base", type=Path, help="trusted pre-change checkout with an adopted boundary")
    parser.add_argument("--require-boundary", action="store_true",
                        help="fail on missing policy or unused legacy entries")
    parser.add_argument("--inventory", action="store_true",
                        help="print observed entries for review only, never a gate")
    args = parser.parse_args()
    if args.inventory and (args.base is not None or args.require_boundary):
        parser.error("--inventory cannot replace a required check")
    try:
        return check(args.repo, args.base, args.require_boundary, args.inventory)
    except InvalidBoundary as exc:
        reason = str(exc)
    except (OSError, ValueError, re.error, OverflowError, RecursionError) as exc:
        reason = type(exc).__name__
    parser.exit(2, f"REQUIRED_GATE_FAILURE: cannot check {CONFIG}: {reason}\n")


if __name__ == "__main__":
    raise SystemExit(main())
