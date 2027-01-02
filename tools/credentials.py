"""Resolve repository credentials from the environment or macOS Keychain."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
from unicodedata import category

from harness.computer.protocol import read_json

ROOT = Path(__file__).resolve().parents[1]
CREDENTIALS = ROOT / '.runtime' / 'state/credentials.json'


def _read_entries(mapping: Path) -> dict:
    try:
        # Inspect the path itself so a dangling symlink still reaches read_json.
        try:
            mapping.lstat()
        except FileNotFoundError:
            return {}
        entries = read_json(mapping, 65536)
    except (ValueError, OSError):
        raise ValueError(f'Credential map {mapping} is not a bounded regular JSON file') from None
    if type(entries) is not dict:
        raise ValueError(f'Credential map {mapping} must be a JSON object')
    return entries


def _service(name: str, entry: object) -> str:
    if (type(name) is not str or not 1 <= len(name) <= 128
            or any(char.isspace() or category(char) == 'Cc' for char in name)):
        raise ValueError('Invalid credential map entry name')
    service = entry['keychain_service'] if type(entry) is dict and set(entry) == {'keychain_service'} else None
    if type(service) is not str or not 1 <= len(service) <= 256 or '\0' in service or service.splitlines() != [service]:
        raise ValueError(f'Invalid credential map entry for {name}; use {{"keychain_service": "NAME"}}')
    return service


def read_credential_map(mapping: Path = CREDENTIALS) -> dict[str, str]:
    """Read and validate every credential name and its Keychain service."""
    return {name: _service(name, entry) for name, entry in _read_entries(mapping).items()}


def credential(name: str, *, environ=os.environ, mapping: Path = CREDENTIALS, run=subprocess.run) -> str | None:
    """Return a credential to its caller without printing, logging, or writing it."""
    if environ.get(name):
        return environ[name]
    entries = _read_entries(mapping)
    if name not in entries:
        return None
    service = _service(name, entries[name])
    try:
        # Allow time for a locked keychain's unlock dialog.
        found = run(['/usr/bin/security', 'find-generic-password', '-s', service, '-w'],
                    capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise ValueError(f'Keychain item {service!r} for {name} timed out; unlock the keychain') from None
    except (OSError, UnicodeError):
        raise ValueError(f'Keychain item {service!r} for {name} is unavailable') from None
    value = found.stdout.rstrip('\n') if found.returncode == 0 else ''
    if not value:
        raise ValueError(f'Keychain item {service!r} for {name} is unavailable')
    return value


def require_credential(name: str, *, environ=os.environ, mapping: Path = CREDENTIALS, run=subprocess.run) -> str:
    """Resolve a required credential or report where it can be configured."""
    value = credential(name, environ=environ, mapping=mapping, run=run)
    if value is None:
        raise ValueError(f'Credential {name} is missing from the environment and {mapping}')
    return value


def credential_status(name: str, *, environ=os.environ, mapping: Path = CREDENTIALS, run=subprocess.run) -> dict:
    """Check environment and Keychain item metadata without printing or returning passwords."""
    status = dict(name=name, source=None, keychain_service=None, present=False, mapping=str(mapping))
    if environ.get(name):
        return {**status, 'source': 'env', 'present': True}
    entries = _read_entries(mapping)
    if name not in entries:
        return status
    service = _service(name, entries[name])
    try:
        found = run(['/usr/bin/security', 'find-generic-password', '-s', service],
                    capture_output=True, text=True, timeout=15)
    except (subprocess.TimeoutExpired, OSError, UnicodeError):
        raise ValueError(f'Could not check Keychain item {service!r} for {name}') from None
    return {**status, 'source': 'keychain', 'keychain_service': service, 'present': found.returncode == 0}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Check credential availability without retrieving secrets.')
    commands = parser.add_subparsers(dest='command', required=True)
    check = commands.add_parser('check', help='Show credential metadata')
    check.add_argument('names', metavar='NAME', nargs='*')
    args = parser.parse_args(argv)
    try:
        names = list(args.names) if args.names else list(read_credential_map(CREDENTIALS))
        statuses = [credential_status(name, mapping=CREDENTIALS) for name in names]
    except ValueError as exc:
        parser.exit(1, f'{exc}\n')
    print(json.dumps(statuses))
    return int(not statuses or not all(status['present'] for status in statuses))


if __name__ == '__main__':
    raise SystemExit(main())
