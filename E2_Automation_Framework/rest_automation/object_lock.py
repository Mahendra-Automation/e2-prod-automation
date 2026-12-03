from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc154_create_locked_bucket(ctx):
    """Create locked bucket."""
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        response = ctx.call("get_object_lock_configuration",{"Bucket":bucket})
        ctx.equal(response["ObjectLockConfiguration"]["ObjectLockEnabled"],"Enabled","Bucket Object Lock")

tc154_create_locked_bucket.tc_id = "TC154"

def tc155_enable_and_read_legal_hold(ctx):
    """Enable and read legal hold."""
    from .fixtures import locked_versions
    with locked_versions(ctx) as (target,):
        ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"ON"}))
        response=ctx.call("get_object_legal_hold",target)
        ctx.equal(response["LegalHold"]["Status"],"ON","Legal hold state")

tc155_enable_and_read_legal_hold.tc_id = "TC155"

def tc156_release_hold_then_delete(ctx):
    """Release hold then delete."""
    from .fixtures import locked_versions
    with locked_versions(ctx) as versions:
        target=versions[0]
        ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"ON"}))
        ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"OFF"}))
        ctx.call("delete_object",target,204)
        versions.remove(target)
        ctx.call("get_object",target,404,"NoSuchKey")

tc156_release_hold_then_delete.tc_id = "TC156"

def tc157_invalid_lock_configuration(ctx):
    """Invalid lock configuration."""
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = {"Bucket": bucket}
        before = ctx.call("get_object_lock_configuration", target)["ObjectLockConfiguration"]
        bad = {
            "ObjectLockEnabled": "Enabled",
            "Rule": {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": 1, "Years": 1}},
        }
        ctx.call("put_object_lock_configuration", dict(target, ObjectLockConfiguration=bad),
                 400, "MalformedXML", "either Days or Years must be specified, not both")
        after = ctx.call("get_object_lock_configuration", target)["ObjectLockConfiguration"]
        ctx.equal(after, before, "Object Lock configuration after the rejected update")


tc157_invalid_lock_configuration.tc_id = "TC157"

def tc158_legal_hold_permission_denied(ctx):
    """Legal hold permission denied."""
    from .fixtures import locked_versions
    with ctx.restricted_client("read_only") as use, locked_versions(ctx) as (target,):
        ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"OFF"}))
        with use():
            ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"ON"}),403,"AccessDenied")
        ctx.equal(ctx.call("get_object_legal_hold",target)["LegalHold"]["Status"],"OFF","Denied legal hold left version unchanged")

tc158_legal_hold_permission_denied.tc_id = "TC158"

def tc159_delete_held_version(ctx):
    """Delete held version."""
    from .fixtures import locked_versions
    with locked_versions(ctx) as (target,):
        ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"ON"}))
        ctx.call("delete_object", target, 400, "InvalidRequest",
                 "Object is WORM protected and cannot be overwritten")
        ctx.compare_file(target, "upload_primary.bin")

tc159_delete_held_version.tc_id = "TC159"

def tc160_version_specific_hold(ctx):
    """Version specific hold."""
    from .fixtures import locked_versions
    with locked_versions(ctx, count=2) as (older,newer):
        for target,state in ((older,"ON"),(newer,"OFF")):
            ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":state}))
        ctx.equal(ctx.call("get_object_legal_hold",older)["LegalHold"]["Status"],"ON","Older version hold")
        ctx.equal(ctx.call("get_object_legal_hold",newer)["LegalHold"]["Status"],"OFF","Newer version hold")

tc160_version_specific_hold.tc_id = "TC160"

def tc161_repeat_hold_toggle(ctx):
    """Repeat hold toggle."""
    from .fixtures import locked_versions
    with locked_versions(ctx) as (target,):
        for state in ("ON","OFF","ON","OFF"):
            ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":state}))
            ctx.equal(ctx.call("get_object_legal_hold",target)["LegalHold"]["Status"],state,"Legal hold toggle")

tc161_repeat_hold_toggle.tc_id = "TC161"

def tc162_hold_and_retention_interaction(ctx):
    """Hold and retention interaction."""
    from .retention_fixtures import check_retention, deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    worm_message = "Object is WORM protected and cannot be overwritten"
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        set_retention(ctx, target, "GOVERNANCE", until, status=204)
        ctx.call("put_object_legal_hold", dict(target, LegalHold={"Status": "ON"}))
        try:
            ctx.call("delete_object", dict(target, BypassGovernanceRetention=True),
                     400, "InvalidRequest", worm_message)
            ctx.compare_file(target, "upload_primary.bin")
        finally:
            ctx.call("put_object_legal_hold", dict(target, LegalHold={"Status": "OFF"}))
        check_retention(ctx, target, "GOVERNANCE", until)
        ctx.call("delete_object", target, 400, "InvalidRequest", worm_message)
        ctx.compare_file(target, "upload_primary.bin")


tc162_hold_and_retention_interaction.tc_id = "TC162"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc154_create_locked_bucket,
    tc155_enable_and_read_legal_hold,
    tc156_release_hold_then_delete,
    tc157_invalid_lock_configuration,
    tc158_legal_hold_permission_denied,
    tc159_delete_held_version,
    tc160_version_specific_hold,
    tc161_repeat_hold_toggle,
    tc162_hold_and_retention_interaction,
]
