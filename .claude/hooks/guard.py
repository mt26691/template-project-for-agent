#!/usr/bin/env python3
"""PreToolUse guard for Bash: blocks force pushes, pushes to main and commits that skip hooks.

It splits the command into words the way a shell does, so text inside quotes never counts.
It is a seat belt, not a security boundary: a script can still do what this blocks.
"""
import json
import os
import re
import subprocess
import sys

PROTECTED = {"main", "master"}
WRAPPERS = {"sudo", "env", "command", "builtin", "exec", "time", "timeout", "nice", "nohup", "stdbuf", "xargs"}
KEYWORDS = {"!", "{", "if", "then", "elif", "else", "do", "while", "until"}
SHELLS = {"bash", "sh", "zsh", "dash"}
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
PUSH_VALUE_OPTIONS = {"--push-option", "--receive-pack", "--exec", "--repo"}
COMMIT_VALUE_OPTIONS = {"--message", "--file", "--author", "--date", "--template", "--cleanup", "--fixup",
                        "--squash", "--trailer", "--reuse-message", "--reedit-message", "--pathspec-from-file"}
HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*\n)(?:.*\n)*?[ \t]*\2[ \t]*$", re.M)


def split_commands(text):
    """Split a command line into simple commands, each a list of words with the quotes removed."""
    text = HEREDOC.sub(r"\3", text)
    commands, words, word, skip_next, i = [], [], None, False, 0

    def end_word():
        nonlocal word, skip_next
        if word is not None:
            if not skip_next:
                words.append(word)
            word, skip_next = None, False

    def end_command():
        nonlocal words, skip_next
        end_word()
        skip_next = False
        if words:
            commands.append(words)
        words = []

    while i < len(text):
        char = text[i]
        if char == "'":
            end = text.find("'", i + 1)
            end = len(text) if end < 0 else end
            word = (word or "") + text[i + 1:end]
            i = end
        elif char == '"':
            word, i = word or "", i + 1
            while i < len(text) and text[i] != '"':
                i += text[i] == "\\"
                word += text[i:i + 1]
                i += 1
        elif char == "\\":
            i += 1
            if text[i:i + 1] != "\n":
                word = (word or "") + text[i:i + 1]
        elif char == "#" and word is None:
            end = text.find("\n", i)
            i = len(text) if end < 0 else end - 1
        elif char in " \t\r":
            end_word()
        elif char in "<>":
            # A redirect: drop its file descriptor and its target.
            if word is not None and word.isdigit():
                word = None
            end_word()
            i += len(re.match(r"[<>]+[&|]?", text[i:]).group()) - 1
            skip_next = True
        elif char in ";&|()`\n":
            end_command()
        else:
            word = (word or "") + char
        i += 1
    end_command()
    return commands


def current_branch(cwd):
    run = subprocess.run(["git", "-C", cwd, "symbolic-ref", "--short", "-q", "HEAD"],
                         capture_output=True, text=True)
    return run.stdout.strip()


def check_push(args, cwd):
    refs, force, delete, everything, tags_only, i = [], False, False, False, False, 0
    while i < len(args):
        arg, name = args[i], args[i].split("=")[0]
        if name in PUSH_VALUE_OPTIONS and "=" not in arg:
            i += 1
        elif arg.startswith("--"):
            force |= name == "--force"
            everything |= name in ("--mirror", "--all", "--branches")
            delete |= name == "--delete"
            tags_only |= name == "--tags"
        elif arg.startswith("-") and len(arg) > 1:
            letters = arg[1:].split("o")[0]
            force |= "f" in letters
            delete |= "d" in letters
            i += arg.endswith("o")
        else:
            refs.append(arg)
        i += 1
    refs = refs[1:]  # the first one is the remote

    if force or any(ref.startswith("+") for ref in refs):
        return "Force push is blocked: it can erase other people's commits. " \
               "Use --force-with-lease on your own feature branch."
    if everything:
        return "This pushes every branch, main included. Push one feature branch by name."
    if not refs and not tags_only:
        refs = ["HEAD"]
    for ref in refs:
        target = ref.split(":")[-1]
        if target in ("HEAD", "@"):
            target = current_branch(cwd)
        if re.sub(r"^refs/heads/", "", target) in PROTECTED or target == "refs/heads/*":
            what = "Deleting" if delete or ref.startswith(":") else "Pushing to"
            return f"{what} main is blocked. Push a feature branch and open a PR."
    return None


def check_commit(args):
    i = 0
    while i < len(args) and args[i] != "--":
        arg = args[i]
        if arg in COMMIT_VALUE_OPTIONS:
            i += 1
        elif arg.startswith("--no-v") and "--no-verify".startswith(arg):
            return "--no-verify skips the checks. Fix what the hook reports instead."
        elif re.match(r"-[a-zA-Z]", arg):
            for at, letter in enumerate(arg[1:], 2):
                if letter == "n":
                    return "-n is --no-verify, which skips the checks. Fix what the hook reports instead."
                if letter in "mFCct":  # these take a value: the rest of this word, or the next word
                    i += at == len(arg)
                    break
                if letter in "uS":  # these take an optional value from the rest of this word
                    break
        i += 1
    return None


def check_text(text, cwd):
    for words in split_commands(text):
        while words and (words[0] in KEYWORDS or re.match(r"[A-Za-z_]\w*\+?=", words[0])):
            words = words[1:]
        if words and words[0] in WRAPPERS:
            start = next((n for n, w in enumerate(words) if os.path.basename(w) in SHELLS | {"git"}), len(words))
            words = words[start:]
        if not words:
            continue
        name, args, reason = os.path.basename(words[0]), words[1:], None
        if name == "cd" and args:
            cwd = os.path.join(cwd, os.path.expanduser(args[-1]))
        elif name == "eval":
            reason = check_text(" ".join(args), cwd)
        elif name in SHELLS:
            flag = next((n for n, a in enumerate(args) if re.fullmatch(r"-[a-z]*c[a-z]*", a)), None)
            reason = check_text(args[flag + 1], cwd) if flag is not None and flag + 1 < len(args) else None
        elif name == "git":
            where, i = cwd, 0
            while i < len(args) and args[i].startswith("-"):
                if args[i] == "-C" and i + 1 < len(args):
                    where = os.path.join(where, args[i + 1])
                i += 2 if args[i] in GIT_VALUE_OPTIONS else 1
            if args[i:i + 1] == ["push"]:
                reason = check_push(args[i + 1:], where)
            elif args[i:i + 1] == ["commit"]:
                reason = check_commit(args[i + 1:])
        if reason:
            return reason
    return None


def main():
    data = json.load(sys.stdin)
    reason = check_text(data.get("tool_input", {}).get("command") or "", data.get("cwd") or os.getcwd())
    if reason:
        print(f"guard: {reason}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
