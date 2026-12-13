"""Bounded polling for tests that observe asynchronous fixture state."""

import time


def wait_for(predicate, timeout=5.0, *, interval=0.02):
    deadline = time.monotonic() + timeout
    while True:
        if value := predicate():
            return value
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError('condition never became true')
        time.sleep(min(interval, remaining))
