from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc100_delete_single_object(ctx):
    """Delete single object."""
    with ctx.bucket() as bucket:
        with ctx.object(bucket) as (params, _):
            ctx.compare_file(params,"upload_primary.bin")
        ctx.call("get_object",params,404,"NoSuchKey")

tc100_delete_single_object.tc_id = "TC100"

def tc101_delete_specific_version(ctx):
    """Delete specific version."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        ctx.call("delete_object",dict(target,VersionId=versions[0]),204)
        result=ctx.call("list_object_versions",{"Bucket":target["Bucket"],"Prefix":target["Key"]})
        ctx.equal([v["VersionId"] for v in result["Versions"]],[versions[1]],"Wrong surviving versions")
        ctx.compare_file(target,"upload_replacement.bin")

tc101_delete_specific_version.tc_id = "TC101"

def tc102_delete_batch_and_inspect_items(ctx):
    """Delete batch and inspect items."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (a,_), ctx.object(bucket) as (b,_):
        keys = [a["Key"],b["Key"]]
        reply = ctx.call("delete_objects",{"Bucket":bucket,"Delete":{"Objects":[{"Key":key} for key in keys]}})
        ctx.equal(reply.get("Errors",[]),[],"Batch returned per-object errors")
        ctx.equal(sorted(v["Key"] for v in reply["Deleted"]),sorted(keys),"Batch did not confirm both deletions")
        ctx.equal(ctx.call("list_objects_v2",{"Bucket":bucket})["KeyCount"],0,"Deleted objects remain")

tc102_delete_batch_and_inspect_items.tc_id = "TC102"

def tc103_deny_unauthorized_delete(ctx):
    """Deny unauthorized delete."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use():
            ctx.call("delete_object",target,403,"AccessDenied")
        ctx.compare_file(target,"upload_primary.bin")

tc103_deny_unauthorized_delete.tc_id = "TC103"

def tc104_malformed_delete_xml(ctx):
    """Malformed delete XML."""
    from .wire import signed_case_request
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        signed_case_request(ctx, "POST", f"/{bucket}?delete", body=b"<Delete><Object>",
                            status=400, error="MalformedXML")
        ctx.compare_file(target, "upload_primary.bin")

tc104_malformed_delete_xml.tc_id = "TC104"

def tc105_delete_retained_version_denied(ctx):
    """Delete retained version denied."""
    from .retention_fixtures import deadline, duration, put_version, set_retention
    seconds = duration(ctx)
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = put_version(ctx, bucket)
        until = deadline(seconds)
        set_retention(ctx, target, "GOVERNANCE", until, status=204)
        ctx.call("delete_object", target, 400, "InvalidRequest",
                 "Object is WORM protected and cannot be overwritten")
        ctx.compare_file(target, "upload_primary.bin")

tc105_delete_retained_version_denied.tc_id = "TC105"

def tc106_repeat_object_delete(ctx):
    """Repeat object delete."""
    with ctx.bucket() as bucket:
        with ctx.object(bucket) as (params, _):
            ctx.call("delete_object",params,204)
        ctx.call("head_object",params,404,"404")

tc106_repeat_object_delete.tc_id = "TC106"

def tc107_mixed_batch_results(ctx):
    """Mixed batch results."""
    from .retention_fixtures import put_version
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        protected, ordinary = put_version(ctx, bucket), put_version(ctx, bucket)
        ctx.call("put_object_legal_hold", dict(protected, LegalHold={"Status": "ON"}))
        try:
            identifiers = [{k: obj[k] for k in ("Key", "VersionId")} for obj in (protected, ordinary)]
            result = ctx.call("delete_objects", {"Bucket": bucket, "Delete": {"Objects": identifiers}})
            ctx.equal([(v["Key"], v["VersionId"]) for v in result.get("Deleted", [])],
                      [(ordinary["Key"], ordinary["VersionId"])], "Successful batch member")
            ctx.equal([(v["Key"], v["VersionId"], v["Code"]) for v in result.get("Errors", [])],
                      [(protected["Key"], protected["VersionId"], "InvalidRequest")], "Rejected batch member")
            ctx.call("head_object", ordinary, 404, "404")
            ctx.compare_file(protected, "upload_primary.bin")
        finally:
            ctx.call("put_object_legal_hold", dict(protected, LegalHold={"Status": "OFF"}))

tc107_mixed_batch_results.tc_id = "TC107"

def tc108_batch_count_boundaries(ctx):
    """Batch count boundaries."""
    with ctx.bucket() as bucket:
        keys = [{"Key":f"absent/{index}"} for index in range(1000)]
        for batch in (keys, keys + [{"Key": "absent/extra"}]):
            payload = {"Bucket": bucket, "Delete": {"Objects": batch}}
            response = ctx.call("delete_objects", payload, 200)
            ctx.equal(response.get("Errors", []), [], f"{len(batch)}-key batch errors")
            ctx.equal(len(response.get("Deleted", [])), len(batch), "Delete acknowledgments")

tc108_batch_count_boundaries.tc_id = "TC108"

def tc231_delete_two_explicit_versions(ctx):
    """Delete two explicit versions."""
    from .fixtures import revisions
    names=("upload_primary.bin","upload_replacement.bin","upload_primary.bin")
    with revisions(ctx,names) as (target,versions):
        reply=ctx.call("delete_objects",{"Bucket":target["Bucket"],"Delete":{"Objects":[{"Key":target["Key"],"VersionId":v} for v in versions[:2]]}})
        ctx.equal(reply.get("Errors",[]),[],"Batch had per-version failures")
        ctx.equal({v["VersionId"] for v in reply["Deleted"]},set(versions[:2]),"Wrong deleted versions")
        ctx.compare_file(dict(target,VersionId=versions[2]),names[2])

tc231_delete_two_explicit_versions.tc_id = "TC231"

def tc232_restore_after_marker_deletion(ctx):
    """Restore after marker deletion."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        marker=ctx.call("delete_object",target,204)
        ctx.call("delete_object",dict(target,VersionId=marker["VersionId"]),204)
        head=ctx.call("head_object",target)
        ctx.equal(head["VersionId"],versions[-1],"Wrong version restored")
        ctx.compare_file(target,"upload_replacement.bin")

tc232_restore_after_marker_deletion.tc_id = "TC232"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc100_delete_single_object,
    tc101_delete_specific_version,
    tc102_delete_batch_and_inspect_items,
    tc103_deny_unauthorized_delete,
    tc104_malformed_delete_xml,
    tc105_delete_retained_version_denied,
    tc106_repeat_object_delete,
    tc107_mixed_batch_results,
    tc108_batch_count_boundaries,
    tc231_delete_two_explicit_versions,
    tc232_restore_after_marker_deletion,
]
