"""Offline deployment of the demonstration CLI into disposable storage."""

from shutil import copytree

copytree("app", "/tmp/installed")
