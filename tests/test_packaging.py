import pathlib
import pytest

tomllib = pytest.importorskip("tomllib")  # Python >= 3.11

import openrevu

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_pyproject_is_valid_and_versions_agree():
    meta = tomllib.loads((ROOT / "pyproject.toml").read_text())
    proj = meta["project"]
    assert proj["name"] == "openrevu" and proj["version"] == openrevu.__version__
    assert {"pymupdf>=1.24.3", "PyQt5>=5.15", "numpy"} <= set(proj["dependencies"])
    assert set(proj["scripts"]) == {"openrevu", "openrevu-cli"}
    assert {"sign", "fill", "test"} <= set(proj["optional-dependencies"])
    assert "build-system" in meta


def test_readme_screenshots_do_not_carry_the_local_login_name():
    """make_screenshots.py writes markups whose author would otherwise be whoever runs it."""
    import os
    import subprocess
    import sys
    code = ("import sys, getpass; sys.path.insert(0, 'docs'); import make_screenshots; "
            "print(getpass.getuser())")
    env = {**os.environ, "LOGNAME": "someone-local", "USER": "someone-local", "USERNAME": "someone-local",
           "QT_QPA_PLATFORM": "offscreen"}
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "Reviewer"


def test_every_package_under_openrevu_is_listed_for_setuptools():
    """A subpackage missing from [tool.setuptools] packages is left out of the wheel: the installed app would not start."""
    meta = tomllib.loads((ROOT / "pyproject.toml").read_text())
    on_disk = {".".join(d.relative_to(ROOT).parts) for d in (ROOT / "openrevu").rglob("*") if (d / "__init__.py").is_file()}
    assert set(meta["tool"]["setuptools"]["packages"]) == {"openrevu"} | on_disk
