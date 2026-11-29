"""Provision the isolated offline spike's pinned dependencies."""
import argparse
import hashlib
import json
import subprocess
import sys
import urllib.request
from pathlib import Path


HERE = Path(__file__).resolve().parent


def checked_artifact(root, name, pin):
    path = root / name
    if path.exists():
        with path.open("rb") as existing:
            if hashlib.file_digest(existing, "sha256").hexdigest() == pin["sha256"]:
                return path
    with urllib.request.urlopen(pin["url"], timeout=60) as response:
        data = response.read(64 * 1024 * 1024 + 1)
    if hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {name}")
    temporary = path.with_suffix(".download")
    temporary.write_bytes(data)
    temporary.replace(path)
    return path


def setup(root):
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "venv", str(root / "venv")], check=True)
    subprocess.run([
        str(root / "venv/bin/python"), "-m", "pip", "--isolated",
        "--disable-pip-version-check", "install", "--require-hashes",
        "--only-binary=:all:", "--index-url", "https://pypi.org/simple",
        "--cache-dir", str(root / "pip-cache"), "-r", str(HERE / "requirements-spike.lock"),
    ], check=True)
    wasm = root / "wasm"
    wasm.mkdir(exist_ok=True)
    for name, pin in json.loads((HERE / "wasm-artifacts.json").read_text()).items():
        checked_artifact(wasm, name, pin)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    setup(args.root.resolve())
