"""Names for new buckets created by the test suite."""
from datetime import datetime, timezone
import re
from uuid import uuid4


def new_bucket_name(region, prefix="e2"):
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    suffix = f"-{timestamp}-{uuid4().hex[:10]}"
    stem = re.sub(r"[^a-z0-9-]+", "-", f"{prefix}-{region}".lower())
    stem = stem[:63 - len(suffix)].strip("-") or "e2"
    return stem + suffix
