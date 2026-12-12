"""Check that a PR title follows Conventional Commits. Usage: python packaging/check_pr_title.py "<title>"
A squash merge turns the PR title into the commit message on main, so the title carries the commit's type.
Exit code 0 if the title reads `type(scope): subject`, with the scope and a breaking-change `!` optional."""
import re
import sys

TYPES = ("build", "chore", "ci", "docs", "feat", "fix", "perf", "refactor", "revert", "style", "test")
PATTERN = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([\w./-]+\))?!?: \S")


def main(argv):
    title = argv[1] if len(argv) > 1 else ""
    if PATTERN.match(title):
        print(f"PR title ok: {title}")
        return 0
    print(f"PR title check failed: {title!r}")
    print("Write it as `type(scope): subject`, for example `fix(revu): keep viewports on their drawing (#42)`.")
    print(f"type is one of {', '.join(TYPES)}. The (scope) is optional; add ! before the colon for a breaking change.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
