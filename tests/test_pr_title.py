import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def run_check(title):
    return subprocess.run([sys.executable, str(ROOT / "packaging" / "check_pr_title.py"), title], capture_output=True, text=True)


@pytest.mark.parametrize("title", [
    "feat(theme): Add dark and light themes (#96)",
    "fix: keep the original file when recovered work crashes again (#76)",
    "ci: check that PR titles follow Conventional Commits",
    "refactor(gui)!: split gui.py into a gui package (#101)",
    "docs(adr): record the page-scale decision",
])
def test_conventional_titles_pass(title):
    result = run_check(title)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("title", [
    "Split gui.py into a gui package by area (#101)",   # no type
    "feature: add themes",                              # not a Conventional Commits type
    "Feat: add themes",                                 # type must be lower case
    "feat(theme) add themes",                           # no colon
    "feat(theme):add themes",                           # no space after the colon
    "feat(): add themes",                               # empty scope
    "feat: ",                                           # empty subject
])
def test_other_titles_fail_and_name_the_format(title):
    result = run_check(title)
    assert result.returncode == 1
    assert "type(scope): subject" in result.stdout


def test_pr_title_workflow_runs_the_check_on_title_edits():
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "pr-title.yml").read_text())
    triggers = wf.get("on") or wf.get(True)                      # YAML reads the key "on" as True
    assert "edited" in triggers["pull_request"]["types"]
    steps = wf["jobs"]["title"]["steps"]
    check = next(s for s in steps if "check_pr_title" in str(s.get("run", "")))
    assert check["env"]["TITLE"] == "${{ github.event.pull_request.title }}"
    assert "${{" not in check["run"]                               # the title reaches the shell as data, never as code
