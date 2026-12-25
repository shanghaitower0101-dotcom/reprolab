"""Trusted offline fixture, executed only inside the disposable container."""

import base64
import hashlib
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def install():
    # A second install in a reused workspace must fail.
    Path("installed.marker").touch(exist_ok=False)
    if Path("site").exists():
        raise RuntimeError("prior installation found")
    wheel = "reprolab_demo-1.0-py3-none-any.whl"
    info = "reprolab_demo-1.0.dist-info"
    files = {
        "reprolab_demo.py": b"message = 'offline package imported'\n",
        f"{info}/METADATA": b"Metadata-Version: 2.1\nName: reprolab-demo\nVersion: 1.0\n\n",
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    rows = []
    with zipfile.ZipFile(wheel, "w") as archive:
        for name, data in files.items():
            archive.writestr(zipfile.ZipInfo(name), data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
            rows.append(f"{name},sha256={digest.decode()},{len(data)}\n")
        archive.writestr(zipfile.ZipInfo(f"{info}/RECORD"),
                         "".join(rows) + f"{info}/RECORD,,\n")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-index", "--no-deps",
                    "--no-cache-dir", "--target", "site", wheel], check=True)


mode = sys.argv[1]
if mode == "install":
    install()
elif mode == "install-fail":
    sys.exit(7)
elif mode == "sleep":
    print("waiting", flush=True)
    time.sleep(60)
elif mode in ("run", "run-fail"):
    sys.path.insert(0, "/tmp/site")
    import reprolab_demo

    print(reprolab_demo.message, flush=True)
    os.write(2, b"\xff\x00\n")
    sys.exit(9 if mode == "run-fail" else 0)
else:
    sys.exit("unknown fixture mode")
