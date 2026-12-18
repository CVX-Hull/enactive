"""Exec the exact target only after the custodian publishes its process marker."""
import json
import os
import sys


if __name__ == '__main__':
    with os.fdopen(int(sys.argv[1]), 'rb') as gate:
        payload = gate.read()
    if payload:
        target = json.loads(payload)
        argv = target['argv']
        os.execvpe(argv[0], argv, target['env'])
