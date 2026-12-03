from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc046_upload_and_compare_bytes(ctx):
    """Upload and compare bytes."""
    filename = "upload_primary.bin"
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket, "Key": "case/" + uuid4().hex}
        # PUT https://<regional endpoint>/<bucket>/<key>. The client signs the request.
        with upload(filename).open("rb") as body:
            reply = ctx.call("put_object", dict(target, Body=body), status=200)
        try:
            ctx.equal(bool(reply.get("ETag")), True, "PUT succeeded without an ETag")
            head = ctx.call("head_object", target, status=200)
            ctx.equal(head["ContentLength"], upload(filename).stat().st_size, "Unexpected object size")
            ctx.compare_file(target, filename)
        finally:
            ctx.call("delete_object", target, status=204)


tc046_upload_and_compare_bytes.tc_id = "TC046"

def tc047_overwrite_with_different_file(ctx):
    """Overwrite with different file."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, original):
        with upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object", dict(params, Body=body))
        ctx.compare_file(params, "upload_replacement.bin")

tc047_overwrite_with_different_file.tc_id = "TC047"

def check_uploaded_headers(ctx, response, expected_headers, operation):
    for name, expected in expected_headers.items():
        if name == "Metadata":
            metadata = {key.lower(): value for key, value in response.get("Metadata", {}).items()}
            for key, expected_value in expected.items():
                ctx.equal(metadata.get(key.lower()), expected_value, f"{operation} metadata {key!r}")
        else:
            ctx.equal(response.get(name), expected, f"{operation} header {name}")


def tc048_upload_metadata(ctx):
    """Upload metadata."""
    from .standard_inputs import OBJECT_METADATA
    headers = ctx.inputs.get("headers", OBJECT_METADATA)
    with ctx.bucket() as bucket, ctx.object(bucket, **headers) as (target, _):
        ctx.compare_file(target, "upload_primary.bin")
        metadata = ctx.call("head_object", target)
        check_uploaded_headers(ctx, metadata, headers, "HeadObject")

tc048_upload_metadata.tc_id = "TC048"

def tc049_upload_to_missing_bucket(ctx):
    """Upload to missing bucket."""
    with upload("upload_primary.bin").open("rb") as body:
        ctx.call("put_object", {"Bucket":"e2-absent-"+uuid4().hex,"Key":"test","Body":body},404,"NoSuchBucket")

tc049_upload_to_missing_bucket.tc_id = "TC049"

def tc050_deny_unauthorized_upload(ctx):
    """Deny unauthorized upload."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use(), upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object",dict(target,Body=body),403,"AccessDenied")
        ctx.compare_file(target,"upload_primary.bin")

tc050_deny_unauthorized_upload.tc_id = "TC050"

def tc051_reject_mismatched_checksum(ctx):
    """Reject mismatched checksum."""
    from .standard_inputs import bad_md5
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket, "Key": "bad-digest.bin"}
        data = upload("upload_primary.bin").read_bytes()
        ctx.call("put_object", dict(target, Body=data, ContentMD5=bad_md5(data)), 400, "BadDigest")
        ctx.call("head_object", target, 404, "404")

tc051_reject_mismatched_checksum.tc_id = "TC051"

def tc052_zero_byte_upload(ctx):
    """Zero byte upload."""
    filename = "upload_empty.bin"
    ctx.equal(upload(filename).stat().st_size, 0, "Expected a zero-byte input")
    with ctx.bucket() as bucket, ctx.object(bucket, filename) as (params, _):
        ctx.call("head_object", params)
        ctx.compare_file(params, filename)

tc052_zero_byte_upload.tc_id = "TC052"

def tc053_single_put_size_limit(ctx):
    """Single PUT size limit."""
    filename = ctx.inputs.get("filename", "upload_single_put_5gib.bin")
    path = upload(filename)
    limit = 5 * 1024 ** 3
    if path.stat().st_size != limit:
        raise Blocked(f"TC053 requires exactly {limit} bytes in test_data/uploads/{filename}")
    with ctx.bucket() as bucket, ctx.object(bucket, filename) as (target, result):
        head = ctx.call("head_object", target)
        ctx.equal(head["ContentLength"], limit, "Single PUT object length at the upper limit")
        ctx.equal(head["ETag"], result["ETag"], "ETag returned by PUT and HEAD")

tc053_single_put_size_limit.tc_id = "TC053"

def tc054_interrupted_upload(ctx):
    """Interrupted upload."""
    from .requests import Requests
    from .wire import interrupted_upload

    with ctx.bucket() as bucket:
        target = {"Bucket": bucket, "Key": "interrupted.bin"}
        with Requests(ctx) as run:
            run.data = {"interrupt": {"params": dict(target, filename="upload_primary.bin", interrupt_after_bytes=1)}}
            interrupted_upload(run, "interrupt")
        ctx.call("head_object", target, 404, "404")

tc054_interrupted_upload.tc_id = "TC054"

def tc073_download_checksum(ctx):
    """Download checksum."""
    filename = "upload_primary.bin"
    with ctx.bucket() as bucket, ctx.object(bucket, filename) as (params, _):
        ctx.call("head_object", params)
        ctx.compare_file(params, filename)

tc073_download_checksum.tc_id = "TC073"

def tc074_head_metadata(ctx):
    """Head metadata."""
    from .standard_inputs import OBJECT_METADATA
    headers = ctx.inputs.get("headers", OBJECT_METADATA)
    with ctx.bucket() as bucket, ctx.object(bucket, **headers) as (target, _):
        reply = ctx.call("head_object", target)
        check_uploaded_headers(ctx, reply, headers, "HeadObject")
        ctx.equal(reply["ContentLength"], upload("upload_primary.bin").stat().st_size, "HEAD ContentLength")

tc074_head_metadata.tc_id = "TC074"

def tc075_retrieve_specific_version(ctx):
    """Retrieve specific version."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        ctx.compare_file(dict(target,VersionId=versions[0]),"upload_primary.bin")
        ctx.compare_file(dict(target,VersionId=versions[1]),"upload_replacement.bin")

tc075_retrieve_specific_version.tc_id = "TC075"

def tc076_read_missing_key(ctx):
    """Read missing key."""
    with ctx.bucket() as bucket:
        ctx.call("get_object", {"Bucket":bucket,"Key":uuid4().hex}, 404, "NoSuchKey")

tc076_read_missing_key.tc_id = "TC076"

def tc077_read_absent_version(ctx):
    """Read absent version."""
    from .fixtures import revisions
    with revisions(ctx) as (target, versions):
        ctx.call("get_object", dict(target, VersionId=uuid4().hex), 404, "NoSuchKey")
        ctx.compare_file(dict(target, VersionId=versions[-1]), "upload_replacement.bin")

tc077_read_absent_version.tc_id = "TC077"

def tc078_deny_unauthorized_read(ctx):
    """Deny unauthorized read."""
    with ctx.restricted_client("upload_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use():
            ctx.call("get_object",target,403,"AccessDenied")

tc078_deny_unauthorized_read.tc_id = "TC078"

def tc079_head_and_get_empty_object(ctx):
    """Head and get empty object."""
    filename = "upload_empty.bin"
    ctx.equal(upload(filename).stat().st_size, 0, "Expected a zero-byte input")
    with ctx.bucket() as bucket, ctx.object(bucket, filename) as (params, _):
        ctx.call("head_object", params)
        ctx.compare_file(params, filename)

tc079_head_and_get_empty_object.tc_id = "TC079"

def tc080_read_during_overwrite(ctx):
    """Read during overwrite."""
    from .fixtures import race
    with ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        old=upload("upload_primary.bin").read_bytes()
        new=upload("upload_replacement.bin").read_bytes()
        read, overwrite = race(ctx,("get_object",target),("put_object",dict(target,Body=new)))
        ctx.equal((read[0],overwrite[0]),(200,200),"Concurrent read and overwrite statuses")
        with closing(read[2]["Body"]) as stream:
            body=stream.read()
        ctx.equal(body in (old,new),True,"Read returned fragmented content instead of one complete version")
        ctx.compare_file(target,"upload_replacement.bin")

tc080_read_during_overwrite.tc_id = "TC080"

def tc081_read_current_delete_marker(ctx):
    """Read current delete marker."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        marker=ctx.call("delete_object",target,204)
        ctx.equal(marker.get("DeleteMarker"),True,"Expected delete marker")
        ctx.call("get_object",target,404,"NoSuchKey")
        ctx.compare_file(dict(target,VersionId=versions[0]),"upload_primary.bin")

tc081_read_current_delete_marker.tc_id = "TC081"

def tc234_response_headers_round_trip(ctx):
    """Response headers round trip."""
    from .standard_inputs import OBJECT_METADATA
    headers = ctx.inputs.get("headers", OBJECT_METADATA)
    with ctx.bucket() as bucket, ctx.object(bucket, **headers) as (target, _):
        for op in ("get_object", "head_object"):
            reply = ctx.call(op, target)
            if op == "get_object":
                reply["Body"].close()
            check_uploaded_headers(ctx, reply, headers, op)

tc234_response_headers_round_trip.tc_id = "TC234"

def tc235_stale_write_creates_no_version(ctx):
    """Stale write creates no version."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        old=ctx.call("head_object",dict(target,VersionId=versions[0]))
        with upload("upload_primary.bin").open("rb") as source:
            ctx.call("put_object",dict(target,Body=source,IfMatch=old["ETag"]),412,"PreconditionFailed")
        after=ctx.call("list_object_versions",{"Bucket":target["Bucket"]})
        ctx.equal({v["VersionId"] for v in after["Versions"]},set(versions),"Rejected PUT changed versions")
        ctx.compare_file(target,"upload_replacement.bin")

tc235_stale_write_creates_no_version.tc_id = "TC235"

def tc236_empty_object_create_only(ctx):
    """Empty object create only."""
    filename = "upload_empty.bin"
    ctx.equal(upload(filename).stat().st_size, 0, "Expected a zero-byte input")
    with ctx.bucket() as bucket, ctx.object(bucket, filename, IfNoneMatch="*") as (params, _):
        ctx.call("head_object", params)
        with upload("upload_primary.bin").open("rb") as body:
            ctx.call("put_object", dict(params, Body=body, IfNoneMatch="*"), 412, "PreconditionFailed")
        ctx.compare_file(params, filename)

tc236_empty_object_create_only.tc_id = "TC236"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc046_upload_and_compare_bytes,
    tc047_overwrite_with_different_file,
    tc048_upload_metadata,
    tc049_upload_to_missing_bucket,
    tc050_deny_unauthorized_upload,
    tc051_reject_mismatched_checksum,
    tc052_zero_byte_upload,
    tc053_single_put_size_limit,
    tc054_interrupted_upload,
    tc073_download_checksum,
    tc074_head_metadata,
    tc075_retrieve_specific_version,
    tc076_read_missing_key,
    tc077_read_absent_version,
    tc078_deny_unauthorized_read,
    tc079_head_and_get_empty_object,
    tc080_read_during_overwrite,
    tc081_read_current_delete_marker,
    tc234_response_headers_round_trip,
    tc235_stale_write_creates_no_version,
    tc236_empty_object_create_only,
]
