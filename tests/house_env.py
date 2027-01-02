"""What the drivers of tests/house.npk need beside it: the helper of npkvulkan, and the manifest of Mesa's Vulkan driver that is a program."""

from functools import cache
import os
from pathlib import Path
import subprocess

from suite import CACHE, ROOT


def lavapipe() -> str:
    """"" where there is none"""
    if "NPKTEST_LAVAPIPE" in os.environ:
        return os.environ["NPKTEST_LAVAPIPE"]
    return next((str(p) for folder in ("/usr/share/vulkan/icd.d", "/usr/local/share/vulkan/icd.d", "/etc/vulkan/icd.d") for p in sorted(Path(folder).glob("lvp_icd*.json"))), "")


@cache
def driver() -> Path:
    done = subprocess.run([ROOT.parent / "npkvulkan/scripts/build_driver.sh"], stdout=subprocess.PIPE, text=True, env=os.environ | {"NPKVULKAN_BUILD_DIR": str(CACHE / "driver")})
    assert done.returncode == 0, done.stdout
    return Path(done.stdout.split()[-1])
