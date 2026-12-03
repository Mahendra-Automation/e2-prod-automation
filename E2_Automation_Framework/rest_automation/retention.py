from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload

_WORM_MESSAGE = "Object is WORM protected and cannot be overwritten"


def tc163_set_and_read_retention(ctx):
    """Set and read retention."""
    from .retention_fixtures import deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        set_retention(ctx, target, "GOVERNANCE", until, status=204)

tc163_set_and_read_retention.tc_id = "TC163"

def tc164_extend_retention(ctx):
    """Extend retention."""
    from .retention_fixtures import deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        # Both dates fit within the configured total retention period.
        from datetime import timedelta
        set_retention(ctx, target, "GOVERNANCE", until - timedelta(seconds=seconds // 2), status=204)
        set_retention(ctx, target, "GOVERNANCE", until, status=204)

tc164_extend_retention.tc_id = "TC164"

def tc165_inherit_default_retention(ctx):
    """Inherit default retention."""
    from .retention_fixtures import check_inherited, default_retention, put_version
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket, default_retention(ctx, bucket):
        check_inherited(ctx, put_version(ctx, bucket))

tc165_inherit_default_retention.tc_id = "TC165"

def tc166_invalid_mode_or_timestamp(ctx):
    """Invalid mode or timestamp."""
    from datetime import datetime, timedelta, timezone
    from .fixtures import locked_versions
    with locked_versions(ctx) as (target,):
        expired=datetime.now(timezone.utc)-timedelta(days=1)
        retention = {"Mode": "GOVERNANCE", "RetainUntilDate": expired}
        ctx.call("put_object_retention", dict(target, Retention=retention),
                 400, "MalformedXML", "the retain until date must be in the future")

tc166_invalid_mode_or_timestamp.tc_id = "TC166"

def tc167_reject_shortening(ctx):
    """Reject shortening."""
    from .retention_fixtures import check_retention, deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        from datetime import timedelta
        set_retention(ctx, target, "COMPLIANCE", until, status=204)
        shorter = {"Mode": "COMPLIANCE", "RetainUntilDate": until - timedelta(seconds=seconds // 2)}
        ctx.call("put_object_retention", dict(target, Retention=shorter),
                 400, "InvalidRequest", _WORM_MESSAGE)
        check_retention(ctx, target, "COMPLIANCE", until)

tc167_reject_shortening.tc_id = "TC167"

def tc168_compliance_deletion_denied(ctx):
    """Compliance deletion denied."""
    from .retention_fixtures import check_retention, deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        set_retention(ctx, target, "COMPLIANCE", until, status=204)
        ctx.call("delete_object", dict(target, BypassGovernanceRetention=True),
                 400, "InvalidRequest", _WORM_MESSAGE)
        check_retention(ctx, target, "COMPLIANCE", until)
        ctx.compare_file(target, "upload_primary.bin")

tc168_compliance_deletion_denied.tc_id = "TC168"

def tc169_expiry_boundary(ctx):
    """Expiry boundary."""
    from .retention_fixtures import deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        from datetime import datetime, timezone
        from time import sleep
        set_retention(ctx, target, "COMPLIANCE", until, status=204)
        ctx.call("delete_object", target, 400, "InvalidRequest", _WORM_MESSAGE)
        sleep(max(0, (until - datetime.now(timezone.utc)).total_seconds()) + 1)
        ctx.call("delete_object", target, 204)
        ctx.call("get_object", target, 404, "NoSuchKey")

tc169_expiry_boundary.tc_id = "TC169"

def tc170_governance_bypass_combinations(ctx):
    """Governance bypass combinations."""
    from .retention_fixtures import deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with (
        ctx.restricted_client("governance_bypass_required") as use,
        ctx.bucket(ObjectLockEnabledForBucket=True) as bucket,
    ):
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        set_retention(ctx, target, "GOVERNANCE", until, status=204)
        ctx.call("delete_object", target, 400, "InvalidRequest", _WORM_MESSAGE)
        with use():
            ctx.call("delete_object", dict(target, BypassGovernanceRetention=True), 204)
        ctx.call("get_object", target, 404, "NoSuchKey")

tc170_governance_bypass_combinations.tc_id = "TC170"

def tc171_default_after_prior_upload(ctx):
    """Default after prior upload."""
    from .retention_fixtures import check_inherited, default_retention, put_version
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        first = put_version(ctx, bucket)
        with default_retention(ctx, bucket):
            following = put_version(ctx, bucket, first["Key"])
            check_inherited(ctx, following)
            head = ctx.call("head_object", first)
            ctx.equal(head.get("ObjectLockRetainUntilDate"), None, "Earlier version has no inherited deadline")
            ctx.call("delete_object", first, 204)

tc171_default_after_prior_upload.tc_id = "TC171"

def tc237_read_retention_of_two_versions(ctx):
    """Read retention of two versions."""
    from .retention_fixtures import check_retention, deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        from datetime import timedelta
        second = put_version(ctx, bucket, target["Key"])
        ctx.equal(target["VersionId"] != second["VersionId"], True, "Two different versions")
        shorter = until - timedelta(seconds=seconds // 2)
        set_retention(ctx, target, "GOVERNANCE", shorter, status=204)
        set_retention(ctx, second, "GOVERNANCE", until, status=204)
        check_retention(ctx, target, "GOVERNANCE", shorter)

tc237_read_retention_of_two_versions.tc_id = "TC237"

def tc238_retention_on_unlocked_bucket(ctx):
    """Retention on unlocked bucket."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        ctx.call("get_object_lock_configuration",{"Bucket":bucket},404,"ObjectLockConfigurationNotFoundError")
        ctx.call("get_object_retention",target,400,"InvalidRequest")

tc238_retention_on_unlocked_bucket.tc_id = "TC238"

def tc239_tag_held_version(ctx):
    """Tag held version."""
    from .fixtures import locked_versions
    from .standard_inputs import OBJECT_TAGS
    with locked_versions(ctx) as (target,):
        ctx.call("put_object_legal_hold",dict(target,LegalHold={"Status":"ON"}))
        ctx.call("put_object_tagging",dict(target,Tagging=OBJECT_TAGS))
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"],OBJECT_TAGS["TagSet"],"Tags on held version")
        ctx.equal(ctx.call("get_object_legal_hold",target)["LegalHold"]["Status"],"ON","Tagging keeps legal hold")

tc239_tag_held_version.tc_id = "TC239"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc163_set_and_read_retention,
    tc164_extend_retention,
    tc165_inherit_default_retention,
    tc166_invalid_mode_or_timestamp,
    tc167_reject_shortening,
    tc168_compliance_deletion_denied,
    tc169_expiry_boundary,
    tc170_governance_bypass_combinations,
    tc171_default_after_prior_upload,
    tc237_read_retention_of_two_versions,
    tc238_retention_on_unlocked_bucket,
    tc239_tag_held_version,
]
