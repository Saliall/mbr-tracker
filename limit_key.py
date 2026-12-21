"""Lossless canonical decimal text for a monetary limit (not a float)."""
from decimal import Decimal
import re


def limit_key(value):
    text = str(value).strip().replace(',', '.')
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', text):
        raise ValueError('Invalid tournament limit')
    d = Decimal(text)
    if d <= 0:
        raise ValueError('Invalid tournament limit')
    whole, sep, frac = format(d, 'f').partition('.')
    frac = frac.rstrip('0')
    return whole + (sep + frac if frac else '')
