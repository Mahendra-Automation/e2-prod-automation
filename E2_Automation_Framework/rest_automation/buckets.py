from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, CheckFailed, upload
from .naming_inputs import BUCKET_LENGTHS, invalid_bucket_names, prefixed_and_suffixed_bucket_names


def check_invalid_bucket_names(ctx, rule):
    failures = []
    for name in invalid_bucket_names(rule):
        try:
            ctx.call("create_bucket", {"Bucket": name}, 400, "InvalidBucketName")
        except CheckFailed as exc:
            failures.append(exc)
    if failures:
        raise CheckFailed(failures[0].code, "\n".join(str(failure) for failure in failures))


def tc019_create_dated_regional_bucket(ctx):
    """Create dated regional bucket."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket": bucket})

tc019_create_dated_regional_bucket.tc_id = "TC019"

def tc020_head_new_bucket(ctx):
    """Head new bucket."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket": bucket})

tc020_head_new_bucket.tc_id = "TC020"

def tc021_new_bucket_appears_in_listing(ctx):
    """New bucket appears in listing."""
    with ctx.bucket() as bucket:
        reply = ctx.call("list_buckets", {})
        ctx.equal(bucket in [row["Name"] for row in reply["Buckets"]], True, "Created bucket missing")

tc021_new_bucket_appears_in_listing.tc_id = "TC021"

def tc022_prohibited_bucket_characters(ctx):
    """Prohibited bucket characters."""
    check_invalid_bucket_names(ctx, "characters")

tc022_prohibited_bucket_characters.tc_id = "TC022"

def tc023_accept_bucket_prefixes_and_suffixes(ctx):
    """Accept bucket prefixes and suffixes."""
    failures = []
    for name in prefixed_and_suffixed_bucket_names(ctx.config["region_codes"][ctx.region]):
        target = {"Bucket": name}
        try:
            ctx.call("create_bucket", target, 200)
            ctx.call("head_bucket", target)
        except CheckFailed as exc:
            failures.append(exc)
    if failures:
        raise CheckFailed(failures[0].code, " | ".join(str(failure) for failure in failures))

tc023_accept_bucket_prefixes_and_suffixes.tc_id = "TC023"

def tc024_create_permission_denied(ctx):
    """Create permission denied."""
    from .bucket_names import new_bucket_name
    with ctx.restricted_client("read_only") as use, use():
        ctx.call("create_bucket",{"Bucket":new_bucket_name(ctx.config["region_codes"][ctx.region])},403,"AccessDenied")

tc024_create_permission_denied.tc_id = "TC024"

def tc025_bucket_name_length_limits(ctx):
    """Bucket name length limits."""
    for size in ctx.inputs.get("valid_lengths", BUCKET_LENGTHS):
        name=(uuid4().hex*4)[:size]
        ctx.equal(len(name),size,"Invalid requested boundary")
        params={"Bucket":name}
        ctx.call("create_bucket",params)
        ctx.call("head_bucket",params)

tc025_bucket_name_length_limits.tc_id = "TC025"

def tc026_outside_bucket_name_limits(ctx):
    """Outside bucket name limits."""
    check_invalid_bucket_names(ctx, "length")

tc026_outside_bucket_name_limits.tc_id = "TC026"

def tc027_concurrent_duplicate_creation(ctx):
    """Concurrent duplicate creation."""
    from .bucket_names import new_bucket_name
    from .fixtures import race
    target = {"Bucket": new_bucket_name(ctx.config["region_codes"][ctx.region])}
    first, second = race(ctx, ("create_bucket", target), ("create_bucket", target))
    observed = [(status, error) for status, error, _ in (first, second)]
    ctx.equal(observed, [(200, None), (200, None)],
              f"Concurrent CreateBucket responses for {target['Bucket']}")
    ctx.call("head_bucket", target)


tc027_concurrent_duplicate_creation.tc_id = "TC027"

def tc028_list_accessible_buckets(ctx):
    """List accessible buckets."""
    reply = ctx.call("list_buckets", {})
    ctx.equal(isinstance(reply["Buckets"], list), True, "Missing bucket list")

tc028_list_accessible_buckets.tc_id = "TC028"

def tc029_head_accessible_bucket(ctx):
    """Head accessible bucket."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket": bucket})

tc029_head_accessible_bucket.tc_id = "TC029"

def tc030_read_bucket_location(ctx):
    """Read bucket location."""
    with ctx.bucket() as bucket:
        reply = ctx.call("get_bucket_location", {"Bucket": bucket})
        ctx.equal(reply.get("LocationConstraint") or "us-east-1", ctx.config["region_codes"][ctx.region], "Region mismatch")

tc030_read_bucket_location.tc_id = "TC030"

def tc031_head_absent_bucket(ctx):
    """Head absent bucket."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket":"e2-absent-"+uuid4().hex}, 404, "404")

tc031_head_absent_bucket.tc_id = "TC031"

def tc032_head_inaccessible_bucket(ctx):
    """Head inaccessible bucket."""
    with ctx.restricted_client("assigned_bucket") as use, ctx.bucket() as bucket:
        ctx.call("head_bucket",{"Bucket":bucket})
        with use():
            ctx.call("head_bucket",{"Bucket":bucket},403,"403")

tc032_head_inaccessible_bucket.tc_id = "TC032"

def tc033_location_permission_denied(ctx):
    """Location permission denied."""
    with ctx.restricted_client("assigned_bucket") as use, ctx.bucket() as bucket:
        ctx.call("get_bucket_location",{"Bucket":bucket})
        with use():
            ctx.call("get_bucket_location",{"Bucket":bucket},403,"AccessDenied")

tc033_location_permission_denied.tc_id = "TC033"

def tc034_empty_account_listing(ctx):
    """Empty account listing."""
    reply = ctx.call("list_buckets", {})
    ctx.equal(reply.get("Buckets"), [], "Expected credentials scoped to an empty account")

tc034_empty_account_listing.tc_id = "TC034"

def tc035_listing_after_creation_or_deletion(ctx):
    """Listing after creation or deletion."""
    with ctx.bucket() as bucket:
        names = {item["Name"] for item in ctx.call("list_buckets", {})["Buckets"]}
        ctx.equal(bucket in names, True, "Created bucket missing")
        ctx.call("delete_bucket", {"Bucket": bucket}, 204)
    names = {item["Name"] for item in ctx.call("list_buckets", {})["Buckets"]}
    ctx.equal(bucket in names, False, "Deleted bucket is still listed")

tc035_listing_after_creation_or_deletion.tc_id = "TC035"

def tc036_regional_routing(ctx):
    """Regional routing."""
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        ctx.call("head_bucket", target)
        location = ctx.call("get_bucket_location", target).get("LocationConstraint") or "us-east-1"
        ctx.equal(location, ctx.config["region_codes"][ctx.region], "Bucket endpoint region")

tc036_regional_routing.tc_id = "TC036"

def tc037_delete_empty_bucket(ctx):
    """Delete empty bucket."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket": bucket})
        ctx.call("delete_bucket", {"Bucket": bucket}, 204)
    ctx.call("head_bucket", {"Bucket":bucket}, 404, "404")

tc037_delete_empty_bucket.tc_id = "TC037"

def tc038_deleted_bucket_absent_from_list(ctx):
    """Deleted bucket absent from list."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket": bucket})
        ctx.call("delete_bucket", {"Bucket": bucket}, 204)
    reply = ctx.call("list_buckets", {})
    ctx.equal(bucket in [r["Name"] for r in reply["Buckets"]], False, "Deleted bucket still listed")

tc038_deleted_bucket_absent_from_list.tc_id = "TC038"

def tc039_head_after_delete(ctx):
    """Head after delete."""
    with ctx.bucket() as bucket:
        ctx.call("head_bucket", {"Bucket": bucket})
        ctx.call("delete_bucket", {"Bucket": bucket}, 204)
    ctx.call("head_bucket", {"Bucket":bucket}, 404, "404")

tc039_head_after_delete.tc_id = "TC039"

def verify_nonempty_bucket_delete(ctx, obj):
    bucket = {"Bucket": obj["Bucket"]}
    ctx.compare_file(obj, "upload_primary.bin")

    try:
        ctx.call("delete_bucket", bucket, 409, "BucketNotEmpty")
    except Exception as exc:
        delete_error = exc
        code = getattr(exc, "code", type(exc).__name__)
        delete_result = str(exc)
    else:
        delete_error = None
        code = ctx.code
        delete_result = f"DeleteBucket returned expected HTTP {ctx.code}"

    observations = []
    errors = []
    for label, verify in (
        ("Bucket HEAD", lambda: ctx.call("head_bucket", bucket)),
        ("Object GET and byte comparison", lambda: ctx.compare_file(obj, "upload_primary.bin")),
    ):
        try:
            verify()
        except Exception as exc:
            errors.append(exc)
            observations.append(f"{label} failed ({exc})")
        else:
            observations.append(f"{label} verified HTTP {ctx.code}")

    evidence = " | ".join([delete_result, *observations])
    if delete_error or errors:
        cause = delete_error or errors[0]
        raise CheckFailed(code if delete_error else getattr(cause, "code", type(cause).__name__), evidence) from cause
    return evidence


def tc040_reject_nonempty_bucket_deletion(ctx):
    """Reject nonempty bucket deletion."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        evidence = verify_nonempty_bucket_delete(ctx, params)
    ctx.message = evidence

tc040_reject_nonempty_bucket_deletion.tc_id = "TC040"

def tc041_reject_bucket_with_retained_versions(ctx):
    """Reject bucket with retained versions."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        ctx.call("delete_object",target,204)
        evidence = verify_nonempty_bucket_delete(ctx, dict(target, VersionId=versions[0]))
    ctx.message = evidence

tc041_reject_bucket_with_retained_versions.tc_id = "TC041"

def tc042_deny_unauthorized_bucket_deletion(ctx):
    """Deny unauthorized bucket deletion."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        # Use the owner to verify existence independently of the scoped key.
        ctx.call("head_bucket", target)
        with use():
            ctx.call("delete_bucket", target, 403, "AccessDenied")
        ctx.call("head_bucket", target)

tc042_deny_unauthorized_bucket_deletion.tc_id = "TC042"

def tc043_repeat_deletion(ctx):
    """Repeat deletion."""
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        ctx.call("delete_bucket", target, 204)
        ctx.call("delete_bucket", target, 204)

tc043_repeat_deletion.tc_id = "TC043"

def tc044_upload_concurrent_with_deletion(ctx):
    """Upload concurrent with deletion."""
    from .fixtures import race
    with ctx.bucket() as bucket:
        target={"Bucket":bucket,"Key":"concurrent-put"}
        written, deleted = race(ctx,("put_object",dict(target,Body=b"fixture")),("delete_bucket",{"Bucket":bucket}))
        observed=(written[:2],deleted[:2])
        allowed=(((200,None),(409,"BucketNotEmpty")),((404,"NoSuchBucket"),(204,None)))
        ctx.equal(observed in allowed,True,f"PUT/DELETE race returned {observed}; expected {allowed}")
        if written[0]==200:
            ctx.call("delete_object",target,204)

tc044_upload_concurrent_with_deletion.tc_id = "TC044"

def tc045_recreate_deleted_bucket(ctx):
    """Recreate deleted bucket."""
    with ctx.bucket() as bucket:
        with ctx.object(bucket):
            pass
        ctx.call("delete_bucket", {"Bucket": bucket}, 204)
    params={"Bucket":bucket}
    ctx.call("create_bucket",params)
    ctx.equal(ctx.call("list_objects_v2",params)["KeyCount"],0,"Old objects reappeared")
    ctx.equal(ctx.call("get_bucket_versioning",params).get("Status"),None,"Unexpected versioning state")

tc045_recreate_deleted_bucket.tc_id = "TC045"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc019_create_dated_regional_bucket,
    tc020_head_new_bucket,
    tc021_new_bucket_appears_in_listing,
    tc022_prohibited_bucket_characters,
    tc023_accept_bucket_prefixes_and_suffixes,
    tc024_create_permission_denied,
    tc025_bucket_name_length_limits,
    tc026_outside_bucket_name_limits,
    tc027_concurrent_duplicate_creation,
    tc028_list_accessible_buckets,
    tc029_head_accessible_bucket,
    tc030_read_bucket_location,
    tc031_head_absent_bucket,
    tc032_head_inaccessible_bucket,
    tc033_location_permission_denied,
    # tc034_empty_account_listing,  # Requires a dedicated account with no buckets.
    tc035_listing_after_creation_or_deletion,
    tc036_regional_routing,
    tc037_delete_empty_bucket,
    tc038_deleted_bucket_absent_from_list,
    tc039_head_after_delete,
    tc040_reject_nonempty_bucket_deletion,
    tc041_reject_bucket_with_retained_versions,
    tc042_deny_unauthorized_bucket_deletion,
    tc043_repeat_deletion,
    tc044_upload_concurrent_with_deletion,
    tc045_recreate_deleted_bucket,
]
