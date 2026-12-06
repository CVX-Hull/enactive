"""Canonical exact plain decimal USD grammar and parsing.

Neutral: standard library only. Enforces full-string exact decimal USD strings
matching `\\A(?:0|[1-9][0-9]*)(?:\\.[0-9]*[1-9])?\\Z` everywhere on the wire
(rejecting scientific notation, signs, leading zeros except `"0"`, trailing
fractional zeros, JSON floats, and trailing newlines such as `"0\\n"`).
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import math
import re

CANONICAL_USD_PATTERN = re.compile(r'\A(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?\Z')


def is_canonical_usd(value: object) -> bool:
    """Return True iff `value` is a canonical plain decimal USD string."""
    return isinstance(value, str) and CANONICAL_USD_PATTERN.fullmatch(value) is not None


def parse_usd(value: object, *, error: type[Exception] = ValueError) -> Decimal:
    """Parse one canonical wire USD string into a non-negative `Decimal`."""
    if not is_canonical_usd(value):
        raise error(f'Invalid canonical USD string: {value!r}')
    assert isinstance(value, str)
    return Decimal(value)


def format_usd(amount: Decimal | int, *, error: type[Exception] = ValueError) -> str:
    """Format a non-negative finite `Decimal` or `int` as a canonical USD string."""
    if isinstance(amount, bool) or not isinstance(amount, (Decimal, int)):
        raise error(f'Expected Decimal or int for canonical USD formatting, got {type(amount).__name__}')
    dec = Decimal(amount) if isinstance(amount, int) else amount
    if not dec.is_finite() or dec < 0:
        raise error(f'USD amount must be finite and non-negative: {amount!r}')
    if dec == 0:
        return '0'
    text = format(dec, 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    if not is_canonical_usd(text):
        raise error(f'Failed to normalize USD amount: {amount!r}')
    return text


def parse_provider_usd(value: object, *, error: type[Exception] = ValueError) -> Decimal:
    """Parse an upstream provider-reported USD number once at provider ingress into `Decimal`."""
    if isinstance(value, bool):
        raise error('Boolean is not a valid provider USD amount')
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise error(f'Non-finite provider USD float: {value!r}')
        dec = Decimal(str(value))
    elif isinstance(value, str):
        if not value or value != value.strip():
            raise error(f'Provider USD string has leading/trailing whitespace: {value!r}')
        try:
            dec = Decimal(value)
        except InvalidOperation as exc:
            raise error(f'Invalid provider USD string: {value!r}') from exc
    else:
        raise error(f'Unsupported provider USD type: {type(value).__name__}')
    if not dec.is_finite() or dec < 0:
        raise error(f'Provider USD amount must be finite and non-negative: {value!r}')
    return Decimal(0) if dec == 0 else dec


def verified_pre_dispatch_refusal(fields: dict) -> bool:
    """Return True iff a response-complete event carries all three verified $0 pre-dispatch refusal fields."""
    return (fields.get('cost_source') == 'pre-dispatch-refusal'
            and fields.get('upstream_dispatched') is False
            and fields.get('reported_cost_usd') == '0')
