"""Small trusted programs for controlled environmental comparisons."""

import os
import sys
import time
from pathlib import Path


def prepare():
    Path("settings.txt").write_text("ready", encoding="utf-8")
    for name in ("input.txt", "sample café.txt"):
        Path(name).write_text("sample", encoding="utf-8")


def sensitive():
    settings = Path("settings.txt").read_text()
    profile = os.environ["REPROLAB_PROFILE"]
    source = Path(os.environ["REPROLAB_INPUT"])
    data = source.read_text()
    Path("/tmp/output/report").write_text(data)
    print(settings, profile, os.environ["REPROLAB_LABEL"], source, data)
    print(time.strftime("%H:%M", time.localtime(0)), hash(data))


def robust():
    settings = Path(__file__).with_name("settings.txt").read_text()
    source = Path(os.environ["REPROLAB_INPUT"])
    print(settings, source.read_text(), os.getenv("REPROLAB_PROFILE", "default"))


def wait_for_profile():
    while not os.getenv("REPROLAB_PROFILE"):
        time.sleep(1)


if __name__ == "__main__":
    {"prepare": prepare, "sensitive": sensitive, "robust": robust,
     "wait": wait_for_profile}[sys.argv[1]]()
