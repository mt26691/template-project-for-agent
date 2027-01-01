#!/usr/bin/env python3
"""SubagentStop gate: a senior-engineer cannot finish while its work is red or uncommitted.

It blocks with JSON on stdout, never with exit code 2: when stderr contains "No such file", which failing
tests often print, Claude Code takes exit 2 for a missing hook and lets the agent stop. For the same reason
every error here is a block, and the check has its own time limit below the hook timeout in settings.json.
"""
import json
import os
import re
import signal
import subprocess
import sys
import tempfile

LIMIT_SECONDS = 540
REPORT_LINES = "End your report with the STATUS, BRANCH, WORKTREE, EVIDENCE and NOTES lines."


# Markup and case do not matter: `**Status**: DONE - all green` counts. The template line `DONE | BLOCKED` does not.
STATUS = re.compile(r"^\W*STATUS\W*?:\W*(DONE|BLOCKED)\b(?!\W*\|\W*(?:DONE|BLOCKED))", re.M | re.I)
WORKTREE = re.compile(r"^\W*WORKTREE\W*?:[\s*`]*(.+?)[\s*`]*$", re.M | re.I)


class Block(Exception):
    pass


def git(path, *args):
    return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True)


def read_report(data):
    """The report is the last message. In auto mode it can be the input of a SubagentHandback call instead.

    An older handback does not count: after a new message or any other tool call, the agent must report again.
    """
    last = data.get("last_assistant_message") or ""
    if STATUS.search(last):
        return last
    handback = ""
    try:
        with open(os.path.expanduser(data.get("agent_transcript_path") or ""), encoding="utf-8") as transcript:
            for line in transcript:
                entry = json.loads(line)
                content = (entry.get("message") or {}).get("content")
                parts = content if isinstance(content, list) else []
                if entry.get("type") == "user" and not any(part.get("type") == "tool_result" for part in parts):
                    handback = ""
                for part in parts:
                    if part.get("type") == "tool_use":
                        report = part.get("name") == "SubagentHandback" and part.get("input", {}).get("message")
                        handback = str(report or "")
    except (OSError, ValueError):
        pass
    return handback or last


def run_check(root):
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as output:
        process = subprocess.Popen(["./scripts/check"], cwd=root, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(LIMIT_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            code = f"no result after {LIMIT_SECONDS} seconds"
        output.seek(0)
        return code, "\n".join(output.read().splitlines()[-60:])


def require_clean(root, cause):
    changes = git(root, "status", "--porcelain").stdout.rstrip()
    if changes:
        raise Block(f"{cause} in {root}. Commit them on your task branch, or delete what you do not need.\n{changes}")


def gate(data):
    report = read_report(data)
    statuses = STATUS.findall(report)
    if statuses and statuses[-1].upper() == "BLOCKED":
        return  # always a legal way out, so the gate can never loop forever

    worktrees = WORKTREE.findall(report)
    if not statuses or not worktrees:
        raise Block(REPORT_LINES)

    top = git(worktrees[-1], "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        raise Block(f"WORKTREE is not a git checkout: {worktrees[-1]}")
    root = top.stdout.strip()

    git_dir = git(root, "rev-parse", "--absolute-git-dir").stdout.strip()
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    if git_dir == common:
        raise Block(f"{root} is the main checkout. Report the path of your own worktree.")

    require_clean(root, "Uncommitted changes")
    code, tail = run_check(root)
    if code != 0:
        raise Block(f"./scripts/check failed in {root} (exit: {code}). Fix it, "
                    f"or end with STATUS: BLOCKED and the reason.\n{tail}")
    require_clean(root, "./scripts/check is green, but it changed files")


def main():
    try:
        gate(json.load(sys.stdin))
    except Block as block:
        reason = str(block)
    except Exception as error:  # a crash would let the agent stop
        reason = f"The gate could not run the check: {error!r}. Fix it, or end with STATUS: BLOCKED and the reason."
    else:
        return
    print(json.dumps({"decision": "block", "reason": reason}))


if __name__ == "__main__":
    main()
