from . import buckets, objects, retention, lifecycle, cors, bucket_size, audit_logging

# main.py selects modules here. Each module owns its editable CASES list.
CASES = {
    "buckets": buckets.CASES,
    "objects": objects.CASES,
    "retention": retention.CASES,
    "lifecycle": lifecycle.CASES,
    "cors": cors.CASES,
    "bucket_size": bucket_size.CASES,
    "audit_logging": audit_logging.CASES,
}
