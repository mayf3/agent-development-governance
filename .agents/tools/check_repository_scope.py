"""Check the closed-world charter of a repository without changing its declaration."""
import argparse
import json
import os
from pathlib import Path
import re
import stat

CONFIG = ".agents/local/repository-scope.json"
REQUIRED = {"schema_version", "project", "responsibilities", "non_goals", "scope_roots",
            "entrypoint_owner", "units", "legacy"}
OPTIONAL = {"ignore"}
KINDS = ("units", "docs")
INDEX = "README.md"
SKIP = {".git"}
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*")
DOC_KINDS = ("authority", "contract", "product", "architecture", "proposal", "decision", "change",
             "plan", "assurance", "conformance", "investigation", "guide", "rationale", "evidence",
             "release", "archive", "reference", "entrypoint")


class Invalid(Exception):
    """A declaration, base or scan error. Messages name the rule, never a rejected value."""


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Invalid("duplicate JSON key")
    return result


def text(value, what):
    if not isinstance(value, str) or not value.strip():
        raise Invalid(f"{what} must be nonblank text")
    return value


def parts(name):
    if not isinstance(name, str) or not name.strip() or re.search(r"[\\:\x00-\x1f\n]", name):
        raise Invalid("expected a relative path without control characters")
    if any(part in ("", ".", "..") for part in name.split("/")):
        raise Invalid("expected a relative path without empty, . or .. segments")
    return name.split("/")


def parent(name):
    return name.rpartition("/")[0] or "."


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
            raise Invalid("symlink inside the checked path")
    return path


def records(value, fields, what):
    if not isinstance(value, list):
        raise Invalid(f"{what} must be an array")
    for row in value:
        if not isinstance(row, dict) or set(row) != set(fields):
            raise Invalid(f"invalid {what} fields")
    return value


def unique_strings(value, what, empty=False):
    if (not isinstance(value, list) or (not value and not empty)
            or len(set(map(str, value))) != len(value)
            or not all(isinstance(s, str) and s.strip() for s in value)):
        raise Invalid(f"{what} must contain unique nonblank strings")
    if any(len(parts(s)) != 1 for s in value):
        raise Invalid(f"{what} must contain single-segment names")
    return value


def validate(config):
    if not isinstance(config, dict) or not (REQUIRED <= set(config) <= REQUIRED | OPTIONAL):
        raise Invalid("missing or unexpected scope fields")
    if type(config["schema_version"]) is not int or config["schema_version"] != 1:
        raise Invalid("invalid schema_version")
    text(config["project"], "project")
    unique_strings(config["non_goals"], "non_goals")
    ignored = unique_strings(config.get("ignore", []), "ignore", empty=True)
    identifiers = set()
    for row in records(config["responsibilities"], ("id", "statement"), "responsibilities"):
        if not isinstance(row["id"], str) or not IDENTIFIER.fullmatch(row["id"]) or row["id"] in identifiers:
            raise Invalid("responsibility ids must match [a-z][a-z0-9_]* and be unique")
        text(row["statement"], "responsibility statement")
        identifiers.add(row["id"])
    roots = {}
    for row in records(config["scope_roots"], ("path", "kind"), "scope_roots"):
        name, kind = row["path"], row["kind"]
        if name != ".":
            parts(name)
        if name in roots or kind not in KINDS:
            raise Invalid("scope roots must be unique and typed units or docs")
        roots[name] = kind
    if roots.get(".") != "units":
        raise Invalid("the repository root must be a units scope root")
    if config["entrypoint_owner"] not in identifiers:
        raise Invalid("entrypoint_owner must name a declared responsibility")
    owners, debt, homes = {}, set(), {}
    for row in records(config["units"], ("path", "owner"), "units"):
        name = row["path"]
        parts(name)
        kind = roots.get(parent(name))
        if kind is None or name in owners:
            raise Invalid("each unit must be a unique direct child of a scope root")
        owner = text(row["owner"], "unit owner")
        if kind == "units" and owner not in identifiers:
            raise Invalid("a units-root unit must be owned by a declared responsibility")
        if kind == "docs":
            if owner not in DOC_KINDS:
                raise Invalid("a documentation home must be owned by a document kind")
            if name.rpartition("/")[2] == INDEX:
                raise Invalid("the documentation index is not a unit")
            if owner in homes and homes[owner] != name:
                raise Invalid("a document kind has exactly one home")
            homes[owner] = name
        owners[name] = owner
    if not owners:
        raise Invalid("units must not be empty")
    for row in records(config["legacy"], ("path", "reason"), "legacy"):
        name = row["path"]
        parts(name)
        kind = roots.get(parent(name))
        if kind is None or name in debt or name in owners:
            raise Invalid("each legacy entry must be a unique undeclared direct child of a scope root")
        if kind == "docs" and name.rpartition("/")[2] == INDEX:
            raise Invalid("the documentation index is not legacy debt")
        text(row["reason"], "legacy reason")
        debt.add(name)
    return roots, owners, debt, set(ignored), identifiers, config["entrypoint_owner"]


def full(scope, name):
    return name if scope == "." else f"{scope}/{name}"


def children(directory, scope):
    if not stat.S_ISDIR(directory.lstat().st_mode):
        raise Invalid(f"scope root is not a directory: {scope}")
    return {child.name: stat.S_ISDIR(child.lstat().st_mode)
            for child in sorted(directory.iterdir(), key=lambda item: item.name)}


def scan(root, roots, owners, debt, ignored):
    """Direct children of every scope root; declared entries must be real files or directories."""
    present = {}
    for scope in sorted(roots):
        directory = root if scope == "." else locate(root, scope, optional=True)
        if directory is None:
            raise Invalid(f"scope root is missing: {scope}")
        present[scope] = {name: is_dir for name, is_dir in children(directory, scope).items()
                          if name not in SKIP and name not in ignored}
        for name, is_dir in present[scope].items():
            path, entry = full(scope, name), directory / name
            declared = path in owners or path in debt
            index = roots[scope] == "docs" and not is_dir and name == INDEX
            if (declared or index) and stat.S_ISLNK(entry.lstat().st_mode):
                raise Invalid(f"symlink is not allowed for a declared entry or the documentation index: {path}")
            if path in owners and roots[scope] == "docs" and not is_dir:
                raise Invalid(f"a documentation home must be a directory: {path}")
    return present


def read(root):
    if not root.is_dir():
        raise Invalid("missing repository")
    path = locate(root, CONFIG, optional=True)
    if path is None:
        return None
    if not path.is_file():
        raise Invalid("declaration is not a regular file")
    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    roots, owners, debt, ignored, identifiers, entrypoint = validate(config)
    present = scan(root, roots, owners, debt, ignored)
    return config, roots, owners, debt, ignored, identifiers, entrypoint, present


def violations(roots, present, owners, debt, entrypoint):
    found = {}
    for scope in sorted(roots):
        for name, is_dir in present[scope].items():
            path = full(scope, name)
            if path in debt:
                continue
            if roots[scope] == "docs":
                if not is_dir and name == INDEX:
                    continue
                if path not in owners:
                    found[path] = "MISPLACED_HOME" if is_dir else "MISPLACED_DOC"
            elif path in owners:
                if scope == "." and not is_dir and owners[path] != entrypoint:
                    found[path] = "MISPLACED_ROOT_FILE"
            else:
                found[path] = "UNASSIGNED"
    return found


def tree_files(directory, skipped):
    """Relative paths under one checkout's directory, skipping the names in `skipped`.

    A symbolic link to a directory is listed by `os.walk` among the directories and is
    not followed; it is still a path that appeared, so it is recorded like a file."""
    found = set()
    for current, dirs, files in os.walk(directory):
        dirs[:] = sorted(name for name in dirs if name not in skipped)
        found.update((Path(current) / name).relative_to(directory).as_posix()
                     for name in files if name not in skipped)
        found.update((Path(current) / name).relative_to(directory).as_posix()
                     for name in dirs if (Path(current) / name).is_symlink())
    return found


def in_tree(root, path, kind):
    """Whether `path` is of `kind` in the checkout at `root`; symlinks are not followed."""
    location = root if path == "." else locate(root, path, optional=True)
    return location is not None and kind(location.lstat().st_mode)


def inside_repository(directory):
    """`root` when directory is a Git root, `inside` when below one, else None."""
    for candidate in [directory, *directory.parents]:
        if (candidate / ".git").exists():
            return "root" if candidate == directory else "inside"
    return None


def charter_text(config):
    return config["project"], config["responsibilities"], config["non_goals"], config["entrypoint_owner"]


def check(repo, base, require):
    repo = repo.resolve()  # a relative "." has no parents to search for the repository root
    current = read(repo)
    if current is None:
        if inside_repository(repo) == "inside":
            raise Invalid("run from the repository root, not a subdirectory")
        if require or base is not None:
            raise Invalid(f"the scope declaration is required: {CONFIG}")
        print(f"SKIP: no {CONFIG}")
        return 0
    config, roots, owners, debt, ignored, identifiers, entrypoint, present = current
    new = violations(roots, present, owners, debt, entrypoint)
    existing = {full(scope, name) for scope in roots for name in present[scope]}
    stale = sorted(set(owners) - existing)
    resolved = sorted(debt - existing)
    unused = sorted(identifiers - {o for p, o in owners.items() if roots[parent(p)] == "units"})
    base_failed = []
    added_ids = set()
    retired = []
    if base is not None:
        if repo.samefile(base):
            raise Invalid("--base must be a separate trusted checkout")
        previous = read(base)
        if previous is None:
            raise Invalid(f"expected an adopted scope in --base: {CONFIG}")
        old_roots, old_owners, old_debt, old_ignored, old_ids = previous[1:6]
        # A scope root leaves the charter only once its directory is gone: then nothing escapes the census.
        for path in sorted(old_roots):
            if roots.get(path) == old_roots[path]:
                continue
            if path in roots:
                raise Invalid(f"cannot retype scope root {path} in a ratchet check")
            if in_tree(repo, path, stat.S_ISDIR):
                raise Invalid(f"cannot retire scope root {path} in a ratchet check: its directory still exists")
            retired.append(path)
        if not ignored <= old_ignored:
            raise Invalid("cannot expand ignore in a ratchet check")
        added_ids = identifiers - old_ids
        for identifier in sorted(added_ids):
            print(f"{identifier}: ADDED RESPONSIBILITY")
        for identifier in sorted(old_ids - identifiers):
            print(f"{identifier}: REMOVED RESPONSIBILITY")
        for path in retired:
            print(f"{path}: ROOT RETIRED, its directory is gone")
        skipped = SKIP | old_ignored | ignored

        def in_base(path, kind):
            return in_tree(base, path, kind)

        # A legacy directory is one entry and its inside is not censused, so it must not grow.
        old_debt_dirs = sorted((e for e in old_debt if in_base(e, stat.S_ISDIR)), key=len, reverse=True)
        for entry in old_debt_dirs:
            before = tree_files(locate(base, entry), skipped)
            after = tree_files(locate(repo, entry), skipped) if in_base(entry, stat.S_ISDIR) and in_tree(repo, entry, stat.S_ISDIR) else set()
            base_failed.extend(f"{entry}/{name}: LEGACY GREW inside {entry}" for name in sorted(after - before))
        # A legacy file that became a directory hides whatever was put inside it.
        for entry in sorted(e for e in old_debt if in_base(e, stat.S_ISREG)):
            if in_tree(repo, entry, stat.S_ISDIR):
                base_failed.append(f"{entry}: LEGACY FILE REPLACED BY A DIRECTORY")

        def debt_became_scope(path):
            # Debt becomes scope only by an amendment that the reviewer reads: a new
            # responsibility, or a changed owner of the root files for a root file.
            if owners[path] in added_ids:
                print(f"{path}: RECLASSIFIED under the added responsibility {owners[path]}")
            elif (parent(path) == "." and owners[path] == entrypoint and entrypoint != previous[6]
                  and in_base(path, stat.S_ISREG)):
                print(f"{path}: RECLASSIFIED under the amended entry-point owner {entrypoint}")
            else:
                base_failed.append(f"{path}: RECLASSIFIED under an existing responsibility")

        def enclosing(items):
            """The innermost of `items` that holds the current path as strict content."""
            return max((i for i in items if path.startswith(i + "/")), key=len, default=None)

        # The ratchet blocks expansion and reports tightening. Each candidate path is judged by
        # what it was in the base: debt becomes scope only through an amendment; a unit may be
        # demoted to debt; a path new to the declaration is classified by the base tree.
        for path in sorted(set(owners) | debt):
            existed = in_base(path, stat.S_ISDIR) or in_base(path, stat.S_ISREG)
            ledger_dir = enclosing(old_debt_dirs)
            unit = enclosing(old_owners)
            opaque = unit is not None and unit not in old_roots
            if path in old_debt:
                if path in owners:
                    debt_became_scope(path)
            elif path in old_owners:
                if path in debt:
                    print(f"{path}: DEMOTED from {old_owners[path]} to legacy")
                elif owners[path] != old_owners[path]:
                    print(f"{path}: OWNER CHANGED")
            elif path in owners and not existed:
                continue  # new content under a declared responsibility
            elif path in owners and ledger_dir is not None:
                debt_became_scope(path)  # content of a legacy directory, opened as a unit
            elif path in owners and opaque:
                print(f"{path}: OPENED from inside {unit}")
            elif path in owners:
                print(f"{path}: DECLARED, unassigned in the base")
            elif not existed or ledger_dir is None and not opaque:
                base_failed.append(f"{path}: ADDED LEGACY")
            elif ledger_dir is not None:
                print(f"{path}: SPLIT from legacy {ledger_dir}")
            else:
                print(f"{path}: DEMOTED from inside {unit} to legacy")
        if charter_text(config) != charter_text(previous[0]):
            print("CHARTER TEXT CHANGED (project, responsibilities, non_goals or entrypoint_owner)")
    # A ledger entry or a declared unit that no longer exists pre-authorises whatever
    # later takes its path, so under a ratchet the declaration must describe the tree.
    ratchet = base is not None or require
    failed = bool(new or base_failed or (ratchet and (stale or resolved)))
    for line in base_failed:
        print(line)
    for path, kind in sorted(new.items()):
        print(f"{path}: NEW {kind}")
    for path in stale:
        print(f"{path}: STALE declared unit is missing")
    for path in resolved:
        print(f"{path}: RESOLVED legacy entry, remove it from legacy")
    for identifier in unused:
        print(f"{identifier}: UNASSIGNED_RESPONSIBILITY has no unit")
    for scope in sorted(roots):
        directory = repo if scope == "." else locate(repo, scope)
        for name in sorted(ignored & {c.name for c in directory.iterdir()}):
            print(f"{full(scope, name)}: IGNORED")
    print(f"{'SCOPE_VIOLATION' if failed else 'OK'} roots={len(roots)} units={len(owners)} "
          f"legacy={len(debt)} new={len(new)} stale={len(stale)} resolved={len(resolved)}")
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--base", type=Path, help="trusted pre-change checkout with an adopted scope")
    parser.add_argument("--require-scope", action="store_true",
                        help="a missing declaration is a failure instead of SKIP")
    args = parser.parse_args()
    try:
        return check(args.repo, args.base, args.require_scope)
    except Invalid as exc:
        parser.exit(2, f"Cannot check {CONFIG}: {exc}\n")
    except (OSError, ValueError, TypeError, RecursionError):
        parser.exit(2, f"Cannot check {CONFIG}: unreadable declaration or checkout\n")


if __name__ == "__main__":
    raise SystemExit(main())
