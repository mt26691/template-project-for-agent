#!/usr/bin/env python3
"""Knowledge base and backlog tool. Standard library only, Python 3.9 or later.

  kb.py new feature|task|adr "Title" [--feature F-001]   create a file from its template
  kb.py board                                            features and tasks by status
  kb.py check                                            validate docs/, backlog/ and design/
  kb.py scope T-0001 --base <ref> --head <ref>           is the diff inside the task's paths?
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

# kind: folder, file name pattern, ID format, allowed statuses, required fields
KINDS = {
    "feature": ("docs/product", r"(F-\d{3,})-.+\.md", "F-{:03d}",
                ("draft", "approved", "building", "accepted"), ("id", "title", "status", "ui")),
    "design": ("docs/tech-design", r"(F-\d{3,})-.+\.md", None, None, ("feature", "title")),
    "adr": ("docs/adr", r"(\d{4,})-.+\.md", "{:04d}",
            ("proposed", "accepted", "superseded"), ("id", "title", "status", "supersedes", "superseded_by")),
    "task": ("backlog", r"(T-\d{4,})-.+\.md", "T-{:04d}",
             ("todo", "in_progress", "in_review", "done", "blocked"),
             ("id", "feature", "title", "status", "depends_on", "paths")),
}
LISTS = {"depends_on", "paths", "supersedes"}  # every other field holds one value
NOT_RECORDS = {"vision.md", "README.md"}


class Doc:
    def __init__(self, kind, path):
        self.kind, self.path = kind, path
        self.rel = path.relative_to(ROOT).as_posix()
        self.text = path.read_text(encoding="utf-8", errors="replace")
        self.meta, self.errors = parse_frontmatter(self.text)
        for key, value in self.meta.items():
            if isinstance(value, list) and key not in LISTS:
                self.errors.append(f"has a list in `{key}`, which takes one value")
                self.meta[key] = ", ".join(map(str, value))
        match = re.fullmatch(KINDS[kind][1], path.name)
        self.id = match.group(1) if match else None

    def get(self, key, default=""):
        return self.meta.get(key, default)

    def list(self, key):
        value = self.meta.get(key, [])
        return value if isinstance(value, list) else []


def parse_value(raw):
    raw = raw.strip()
    if raw.startswith('"'):
        return json.loads(raw)
    if len(raw) > 1 and raw[0] == raw[-1] == "'":
        return raw[1:-1].replace("''", "'")
    return re.sub(r"\s+#.*$", "", raw)


def parse_list(raw):
    items = re.findall(r'\s*"(?:[^"\\]|\\.)*"|\s*\'[^\']*\'|[^,]+', raw[1:-1])
    return [parse_value(item) for item in items if item.strip()]


def parse_frontmatter(text):
    """Read the small YAML subset the templates use: `key: value`, `key: [a, b]` and `- item` lists."""
    match = re.match(r"---\r?\n(.*?)\r?\n---\s*(?:\n|$)", text, re.S)
    if not match:
        return {}, ["has no frontmatter. Start the file with a `---` block; copy it from docs/templates/"]
    meta, errors, last = {}, [], None
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.match(r"\s*-\s+(.+)$", line)
        pair = re.match(r"([A-Za-z_]+):(?:\s+(.*))?$", line)
        try:
            if item and last and (meta[last] == "" or isinstance(meta[last], list)):
                meta[last] = (meta[last] or []) + [parse_value(item.group(1))]
            elif pair:
                last, raw = pair.group(1), (pair.group(2) or "").strip()
                if last in meta:
                    errors.append(f"has `{last}` twice in the frontmatter. Keep one")
                inline_list = re.match(r"(\[.*\])\s*(?:#.*)?$", raw)
                meta[last] = parse_list(inline_list.group(1)) if inline_list else parse_value(raw)
            else:
                raise ValueError
        except ValueError:
            errors.append(f"has a frontmatter line that cannot be read: `{line.strip()}`. "
                          "Use `key: value` or `key: [a, b]`")
    return meta, errors


def load(kind):
    folder = ROOT / KINDS[kind][0]
    return [Doc(kind, p) for p in sorted(folder.glob("*.md")) if p.name not in NOT_RECORDS]


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def project_state():
    try:
        return (ROOT / ".claude/project-state").read_text().strip()
    except OSError:
        return "missing"


# --- new ---------------------------------------------------------------------------------------

def slugify(title, limit=50):
    text = unicodedata.normalize("NFKD", title.replace("đ", "d").replace("Đ", "D"))
    text = text.encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return slug if len(slug) <= limit else slug[:limit + 1].rsplit("-", 1)[0][:limit]  # whole words only


def used_ids(kind):
    """IDs in the working tree and on every branch, so two open branches never get the same ID."""
    folder, pattern = KINDS[kind][:2]
    names = [p.name for p in (ROOT / folder).glob("*.md")]
    refs = git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes").stdout.split()
    for ref in refs:
        names += [Path(n).name for n in
                  git("ls-tree", "-r", "--name-only", ref, "--", folder + "/").stdout.splitlines()]
    return {int(re.sub(r"\D", "", m.group(1))) for m in (re.fullmatch(pattern, n) for n in names) if m}


def cmd_new(args):
    title, slug = " ".join(args.title.split()), slugify(args.title)
    if not slug:
        return fail("The title needs at least one letter or digit.")
    if args.kind == "feature" and args.feature != "none":
        return fail("--feature is only for tasks and ADRs.")
    if args.feature != "none" and args.feature not in {d.id for d in load("feature")}:
        return fail(f"{args.feature} does not exist in docs/product/. Create it first, or leave out --feature.")
    folder, _, id_format = KINDS[args.kind][:3]
    new_id = id_format.format(max(used_ids(args.kind), default=0) + 1)
    safe = title if re.fullmatch(r"\w[^:#\"'\\]*", title) else json.dumps(title, ensure_ascii=False)
    text = (ROOT / f"docs/templates/{args.kind}.md").read_text(encoding="utf-8")
    for key, value in {"id": new_id, "title": safe, "feature": args.feature,
                       "date": datetime.date.today().isoformat()}.items():
        text = text.replace("{{" + key + "}}", value)
    path = ROOT / folder / f"{new_id}-{slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(path.relative_to(ROOT).as_posix())
    return 0


# --- board -------------------------------------------------------------------------------------

def section(name, lines, limit=3):
    """At most 4 lines, so the whole board stays under 30."""
    if not lines:
        return []
    hidden = f" (showing {limit} of {len(lines)})" if len(lines) > limit else ""
    return [name + hidden] + [f"  {line}" for line in lines[:limit]]


def short(text, width=90):
    return text if len(text) <= width else text[:width - 3] + "..."


def last_log_line(task):
    log = re.sub(r"<!--.*?-->", "", task.text.partition("\n## Log")[2], flags=re.S)
    lines = [line.strip("-* \t") for line in log.splitlines() if line.strip()]
    return lines[-1] if lines else "no reason in its Log"


def features_on_branches(features):
    """Unmerged feat/ branches hold features that the current branch does not know, or knows an older status of."""
    here = {f.id: f.get("status") for f in features}
    found = {}
    refs = git("for-each-ref", "--no-merged", "HEAD", "--format=%(refname)", "refs/heads/feat", "refs/remotes").stdout
    for ref in refs.split():
        branch = ref.split("/", 2)[2] if ref.startswith("refs/heads/") else ref.split("/", 3)[3]
        if not branch.startswith("feat/"):
            continue
        for path in git("diff", "--name-only", f"HEAD...{ref}", "--", "docs/product/F-*.md").stdout.splitlines():
            meta = parse_frontmatter(git("show", f"{ref}:{path}").stdout)[0] or {}
            fid, status = meta.get("id"), meta.get("status")
            if fid and status and here.get(fid) not in (status, "accepted"):
                found.setdefault(fid, f"{fid} {status}: {short(str(meta.get('title')), 50)} ({branch})")
    return [found[fid] for fid in sorted(found)]


def cmd_board(_args):
    features, tasks = load("feature"), load("task")
    status = {t.id: t.get("status") for t in tasks}
    out = []
    if project_state() == "template":
        out.append("This copy is not set up yet. The user can run /kickoff.")
    counts = [f"{name} {n}" for name in KINDS["task"][3] for n in [list(status.values()).count(name)] if n]
    out.append("TASKS    " + (" | ".join(counts) or "none"))

    lines = []
    for f in features:
        mine = [t for t in tasks if t.get("feature") == f.id]
        if f.get("status") != "accepted":
            done = sum(t.get("status") == "done" for t in mine)
            lines.append(short(f"{f.id} {f.get('status')}: {f.get('title')} ({done}/{len(mine)} tasks done)"))
    accepted = len(features) - len(lines)
    out += section("FEATURES", lines) or [f"FEATURES none open, {accepted} accepted"]

    out += section("OPEN BRANCHES", features_on_branches(features), limit=2)

    ready, waiting = [], []
    for t in tasks:
        needs = [d for d in t.list("depends_on") if status.get(d) != "done"]
        if t.get("status") == "todo":
            label = f"{t.id} {t.get('title')}"
            if needs:
                why = ", ".join(f"{d} ({status.get(d, 'missing')})" for d in needs)
                waiting.append(f"{short(label, 60)} <- needs {short(why, 60)}")
            else:
                ready.append(short(label))
    for name, wanted in (("IN PROGRESS", "in_progress"), ("IN REVIEW", "in_review")):
        out += section(name, [short(f"{t.id} {t.get('title')}") for t in tasks if t.get("status") == wanted])
    out += section("READY (all dependencies done)", ready)
    out += section("WAITING", waiting, limit=2)
    out += section("BLOCKED", [f"{t.id} {short(t.get('title'), 50)}: {short(last_log_line(t))}"
                               for t in tasks if t.get("status") == "blocked"])
    problems = len(find_problems())
    if problems:
        out.append(f"PROBLEMS {problems}. Run: python3 scripts/kb.py check")
    print("\n".join(out))
    return 0


# --- check -------------------------------------------------------------------------------------

def _meet(a, b, wild, same):
    """Can two patterns match the same thing? `wild` stands for any number of items."""
    @lru_cache(maxsize=None)
    def go(i, j):
        if i == len(a) and j == len(b):
            return True
        if i < len(a) and a[i] == wild:
            return go(i + 1, j) or (j < len(b) and go(i, j + 1))
        if j < len(b) and b[j] == wild:
            return go(i, j + 1) or (i < len(a) and go(i + 1, j))
        return i < len(a) and j < len(b) and same(a[i], b[j]) and go(i + 1, j + 1)
    return go(0, 0)


def globs_meet(a, b):
    """True when some file matches both globs. Only `*`, `**` and `?` are special, so `app/[id]` is literal."""
    def parts(glob):
        glob = re.sub(r"^(\./)+", "", glob)
        return tuple((glob + "**" if glob.endswith("/") else glob).split("/"))

    def same_name(x, y):
        return _meet(x, y, "*", lambda p, q: p == q or "?" in (p, q))
    return _meet(parts(a), parts(b), "**", same_name)


def find_cycle(graph):
    """Return one dependency cycle as a list of IDs, or None."""
    done = set()

    def visit(node, trail):
        if node in trail:
            return trail[trail.index(node):] + [node]
        if node in done:
            return None
        for other in graph.get(node, []):
            cycle = visit(other, trail + [node])
            if cycle:
                return cycle
        done.add(node)
        return None

    return next((c for c in (visit(n, []) for n in graph) if c), None)


def broken_links(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    text = re.sub(r"^[ \t]*(```|~~~).*?^[ \t]*\1|<!--.*?-->|`[^`\n]*`", "", text, flags=re.S | re.M)
    inline = re.findall(r"\]\(\s*<?((?:[^()<>\s]|\([^()\s]*\))+)>?[^)]*\)", text)
    references = re.findall(r"^ {0,3}\[[^\]^][^\]]*\]:\s*<?([^<>\s]*[./][^<>\s]*)>?(?:\s+[\"'(].*)?$", text, re.M)
    for target in inline + references:
        clean = unquote(target.split("#")[0])
        if clean and not re.match(r"[a-z][a-z0-9+.-]*:", clean, re.I) and not (path.parent / clean).exists():
            yield target


def check_record(doc):
    """Problems that one file shows on its own."""
    _, pattern, _, statuses, required = KINDS[doc.kind]
    if doc.errors:
        return doc.errors
    out = []
    if not doc.id:
        out.append(f"has a name that does not fit `{pattern}`. Rename it, or move it out of this folder")
    for key in required:
        if key not in doc.meta or doc.meta[key] == "":
            out.append(f"has no `{key}` in the frontmatter. Add it; see docs/templates/")
    own_id = "feature" if doc.kind == "design" else "id"
    if doc.id and doc.get(own_id) not in ("", doc.id):
        out.append(f"has `{own_id}: {doc.get(own_id)}`, but the file name says {doc.id}. Make them equal")
    if statuses and doc.get("status") and doc.get("status") not in statuses:
        out.append(f"has unknown status `{doc.get('status')}`. Use one of: {', '.join(statuses)}")
    if doc.kind == "feature" and doc.get("ui") not in ("", "true", "false"):
        out.append(f"has `ui: {doc.get('ui')}`. Use true or false")
    if doc.kind == "task":
        for key in ("depends_on", "paths"):
            if doc.get(key) != "" and not isinstance(doc.get(key), list):
                out.append(f"has a `{key}` that is not a list. Write it as `{key}: [a, b]`")
        if doc.get("paths") == []:
            out.append("has empty `paths`. List the globs that this task may change")
        for glob in doc.list("paths"):
            if re.search(r"\{.*,.*\}", glob):
                out.append(f"has `{glob}` in `paths`, but braces are literal. Write one glob per variant")
    return out


def find_problems():
    docs = {kind: load(kind) for kind in KINDS}
    out = [f"{d.rel} {e}." for group in docs.values() for d in group for e in check_record(d)]

    for group in docs.values():
        seen = {}
        for d in group:
            if d.id and d.id in seen:
                out.append(f"{d.rel} has the same ID as {seen[d.id]}. Give one of them the next free ID.")
            seen.setdefault(d.id, d.rel)

    features = {d.id for d in docs["feature"]}
    for d in docs["task"] + docs["design"] + docs["adr"]:
        if d.get("feature", "none") not in features | {"none", ""}:
            out.append(f"{d.rel} points to {d.get('feature')}, which is not in docs/product/. Fix the ID.")

    tasks = {t.id: t for t in docs["task"] if t.id}
    for t in tasks.values():
        for needed in t.list("depends_on"):
            if needed not in tasks:
                out.append(f"{t.rel} depends on {needed}, which is not in backlog/. Fix `depends_on`.")
    cycle = find_cycle({i: t.list("depends_on") for i, t in tasks.items()})
    if cycle:
        out.append(f"{tasks[cycle[0]].rel} is in a dependency cycle: {' -> '.join(cycle)}. "
                   "Remove one `depends_on`.")

    # A task in review is not merged yet, so its files are still taken.
    active = [t for t in tasks.values() if t.get("status") in ("in_progress", "in_review")]
    for i, a in enumerate(active):
        for b in active[i + 1:]:
            pair = next(((x, y) for x in a.list("paths") for y in b.list("paths") if globs_meet(x, y)), None)
            if pair:
                out.append(f"{a.rel} and {b.rel} are both active and can change the same files "
                           f"(`{pair[0]}` and `{pair[1]}`). Set one back to todo, or narrow its `paths`.")

    adrs = {d.id: d for d in docs["adr"] if d.id}
    for d in adrs.values():
        new = d.get("superseded_by", "none")
        old = d.list("supersedes") or [d.get("supersedes", "none")]
        if d.get("status") == "superseded" and new not in adrs:
            out.append(f"{d.rel} is superseded but names no replacement. Set `superseded_by` to the new ADR's ID.")
        if d.get("status") != "superseded" and new in adrs:
            out.append(f"{d.rel} has `superseded_by: {new}`. Set its status to superseded.")
        for other, back in [(new, "supersedes")] + [(o, "superseded_by") for o in old]:
            if other in adrs and d.id not in (adrs[other].list(back) or [adrs[other].get(back)]):
                out.append(f"{adrs[other].rel} does not link back to {d.rel}. Set `{back}: {d.id}` there. "
                           "`supersedes` can also be a list.")

    for f in docs["feature"]:
        if f.get("ui") == "true" and f.get("status") == "building" \
                and not any(p.is_dir() for p in (ROOT / "design").glob(f"{f.id}-*")):
            out.append(f"{f.rel} has `ui: true` and is building, but design/{f.id}-<slug>/ does not exist. "
                       "Add the screens first.")

    pages = [p for p in sorted((ROOT / "docs").rglob("*.md")) if ROOT / "docs/templates" not in p.parents]
    for page in pages + sorted((ROOT / "backlog").glob("*.md")) + [ROOT / "CLAUDE.md"]:
        if page.exists():
            out += [f"{page.relative_to(ROOT).as_posix()} links to `{target}`, which does not exist. "
                    "Fix the path or remove the link." for target in broken_links(page)]
    return out


def cmd_check(_args):
    problems = find_problems()
    for problem in problems:
        print(f"kb: {problem}", file=sys.stderr)
    if not problems:
        print("kb: ok")
    return 1 if problems else 0


# --- scope -------------------------------------------------------------------------------------

def cmd_scope(args):
    task = next((t for t in load("task") if t.id == args.task), None)
    if not task:
        return fail(f"{args.task} is not in backlog/.")
    diff = git("diff", "--name-only", "--no-renames", "-z", f"{args.base}...{args.head}")
    if diff.returncode != 0:
        return fail(f"git diff failed: {diff.stderr.strip()}")
    changed = [name for name in diff.stdout.split("\0") if name]
    outside = [name for name in changed if not any(globs_meet(glob, name) for glob in task.list("paths"))]
    if outside:
        print(f"{task.rel} allows {task.list('paths')}, but the diff also touches:", file=sys.stderr)
        print("\n".join(f"  {name}" for name in outside), file=sys.stderr)
        print("Revert those files, or ask the tech lead to widen `paths`.", file=sys.stderr)
        return 1
    print(f"scope: ok, {len(changed)} changed files are inside the paths of {args.task}")
    return 0


def fail(message):
    print(f"kb: {message}", file=sys.stderr)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new")
    new.add_argument("kind", choices=["feature", "task", "adr"])
    new.add_argument("title")
    new.add_argument("--feature", default="none")
    sub.add_parser("board")
    sub.add_parser("check")
    scope = sub.add_parser("scope")
    scope.add_argument("task")
    scope.add_argument("--base", required=True)
    scope.add_argument("--head", required=True)
    args = parser.parse_args()
    return {"new": cmd_new, "board": cmd_board, "check": cmd_check, "scope": cmd_scope}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
