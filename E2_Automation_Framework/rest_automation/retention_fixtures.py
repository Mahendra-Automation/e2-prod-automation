"""Version-specific Object Lock fixtures. Buckets and protected versions are retained."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from case_runtime import Blocked, upload


def duration(ctx):
    seconds = ctx.setting("retention_seconds")
    if type(seconds) is not int or seconds < 2:
        raise Blocked("retention_seconds must be an approved integer of at least two seconds for distinct whole-second deadlines")
    return seconds


def deadline(seconds):
    return datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=seconds)


def put_version(ctx, bucket, key=None):
    target = {"Bucket": bucket, "Key": key or "retention/" + uuid4().hex}
    with upload("upload_primary.bin").open("rb") as body:
        reply = ctx.call("put_object", dict(target, Body=body))
    ctx.equal(bool(reply.get("VersionId")), True, "Object Lock PUT returned a version ID")
    return dict(target, VersionId=reply["VersionId"])


def set_retention(ctx, target, mode, until, *, status=200):
    retention = {"Mode": mode, "RetainUntilDate": until}
    ctx.call("put_object_retention", dict(target, Retention=retention), status=status)
    check_retention(ctx, target, mode, until)


def check_retention(ctx, target, mode, until):
    observed = ctx.call("get_object_retention", target).get("Retention", {})
    ctx.equal(observed.get("Mode"), mode, "Retention mode for " + target["VersionId"])
    ctx.equal(observed.get("RetainUntilDate"), until, "Retain-until for " + target["VersionId"])


@contextmanager
def default_retention(ctx, bucket):
    target = {"Bucket": bucket}
    settings = {"ObjectLockEnabled": "Enabled", "Rule": {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": 1}}}
    ctx.call("put_object_lock_configuration", dict(target, ObjectLockConfiguration=settings))
    try:
        yield
    finally:
        ctx.call("put_object_lock_configuration", dict(target, ObjectLockConfiguration={"ObjectLockEnabled": "Enabled"}))


def check_inherited(ctx, target):
    head = ctx.call("head_object", target)
    expected = head["LastModified"] + timedelta(days=1)
    retention = ctx.call("get_object_retention", target)["Retention"]
    ctx.equal(retention.get("Mode"), "GOVERNANCE", "Inherited retention mode")
    remaining = abs((retention["RetainUntilDate"] - expected).total_seconds())
    ctx.equal(remaining <= 1, True, f"Inherited one-day deadline (difference {remaining}s)")
