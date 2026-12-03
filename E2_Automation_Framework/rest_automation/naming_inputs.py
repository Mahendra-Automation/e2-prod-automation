"""Fixtures for AWS S3 general-purpose bucket and UTF-8 object-key naming."""
from uuid import uuid4

BUCKET_LENGTHS = (3, 63)
KEY_LIMIT = 1024
SPACE_KEY = "naming/quarterly report.txt"
UNICODE_KEY = "naming/caf\u00e9-\u6771\u4eac.txt"
ENCODED_KEY = "naming/encoded +#?%.txt"
KEY_VARIANTS = ("Case.txt", "case.txt", "caf\u00e9.txt", "cafe\u0301.txt")
PATH_KEYS = ("nested//double.txt", "nested/ leading.txt", "nested/trailing.txt ", "trailing-slash/")


def invalid_bucket_names(rule):
    token = uuid4().hex[:10]
    if rule == "characters":
        return (f"e2-Upper-{token}", f"e2_under-{token}")
    if rule == "length":
        return token[:2], (f"e2-{token}" * 6)[:64]
    raise ValueError(f"Unknown bucket naming rule {rule!r}")


def prefixed_and_suffixed_bucket_names(region):
    from .bucket_names import new_bucket_name

    stem = new_bucket_name(region)
    prefixes = ("xn--", "sthree-", "amzn-s3-demo-")
    suffixes = ("-s3alias", "--ol-s3", ".mrap", "--x-s3", "--table-s3", "-an")
    return tuple(prefix + stem for prefix in prefixes) + tuple(stem + suffix for suffix in suffixes)
