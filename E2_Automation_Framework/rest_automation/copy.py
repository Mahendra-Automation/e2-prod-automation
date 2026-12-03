from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload
from .naming_inputs import ENCODED_KEY


def tc091_copy_within_bucket(ctx):
    """Copy within bucket."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        dest = {"Bucket":bucket,"Key":uuid4().hex}
        ctx.call("copy_object", dict(dest, CopySource=params))
        try:
            ctx.compare_file(dest,"upload_primary.bin")
        finally:
            ctx.call("delete_object",dest,204)

tc091_copy_within_bucket.tc_id = "TC091"

def tc092_copy_between_buckets(ctx):
    """Copy between buckets."""
    with ctx.bucket() as src_bucket, ctx.bucket() as dst_bucket, ctx.object(src_bucket) as (source,_):
        dest={"Bucket":dst_bucket,"Key":uuid4().hex}
        ctx.call("copy_object",dict(dest,CopySource=source))
        try:
            ctx.compare_file(dest,"upload_primary.bin")
        finally:
            ctx.call("delete_object",dest,204)

tc092_copy_between_buckets.tc_id = "TC092"

def tc093_copy_specific_version(ctx):
    """Copy specific version."""
    from .fixtures import revisions
    with revisions(ctx) as (source,versions), ctx.bucket() as destination:
        target={"Bucket":destination,"Key":uuid4().hex}
        ctx.call("copy_object",dict(target,CopySource=dict(source,VersionId=versions[0])))
        try:
            ctx.compare_file(target,"upload_primary.bin")
        finally:
            ctx.call("delete_object",target,204)

tc093_copy_specific_version.tc_id = "TC093"

def tc094_missing_copy_source(ctx):
    """Missing copy source."""
    with ctx.bucket() as bucket:
        target = {"Bucket":bucket,"Key":"target"}
        ctx.call("copy_object", dict(target,CopySource={"Bucket":bucket,"Key":"missing"}),404,"NoSuchKey")
        ctx.call("head_object",target,404,"404")

tc094_missing_copy_source.tc_id = "TC094"

def tc095_source_permission_denied(ctx):
    """Source permission denied."""
    with ctx.restricted_client("upload_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (source,_):
        target={"Bucket":bucket,"Key":"denied-copy"}
        with use():
            ctx.call("copy_object",dict(target,CopySource=source),403,"AccessDenied")
        ctx.call("head_object",target,404,"404")

tc095_source_permission_denied.tc_id = "TC095"

def tc096_destination_permission_denied(ctx):
    """Destination permission denied."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (source,_):
        target={"Bucket":bucket,"Key":"denied-copy"}
        with use():
            ctx.call("copy_object",dict(target,CopySource=source),403,"AccessDenied")
        ctx.call("head_object",target,404,"404")

tc096_destination_permission_denied.tc_id = "TC096"

def tc097_overwrite_destination(ctx):
    """Overwrite destination."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (src, _), ctx.object(bucket, "upload_replacement.bin") as (dst, _):
        ctx.call("copy_object",dict(dst,CopySource=src))
        ctx.compare_file(dst,"upload_primary.bin")
        ctx.compare_file(src,"upload_primary.bin")

tc097_overwrite_destination.tc_id = "TC097"

def tc098_copy_encoded_key(ctx):
    """Copy encoded key."""
    with ctx.bucket() as bucket, ctx.object(bucket, key=ctx.inputs.get("key", ENCODED_KEY)) as (params, _):
        dest = {"Bucket":bucket,"Key":uuid4().hex}
        ctx.call("copy_object", dict(dest, CopySource=params))
        try:
            ctx.compare_file(dest,"upload_primary.bin")
        finally:
            ctx.call("delete_object",dest,204)

tc098_copy_encoded_key.tc_id = "TC098"

def tc099_source_modified_during_copy(ctx):
    """Source modified during copy."""
    from .fixtures import race
    with ctx.bucket() as bucket, ctx.object(bucket) as (source,_):
        target={"Bucket":bucket,"Key":"copy-during-overwrite"}
        new=upload("upload_replacement.bin").read_bytes()
        try:
            copied, overwritten=race(ctx,("copy_object",dict(target,CopySource=source)),("put_object",dict(source,Body=new)))
            ctx.equal((copied[0],overwritten[0]),(200,200),"Concurrent copy and overwrite")
            with closing(ctx.call("get_object",target)["Body"]) as body:
                actual=body.read()
            ctx.equal(actual in (new,upload("upload_primary.bin").read_bytes()),True,"Copy must have one complete source revision")
        finally:
            ctx.call("delete_object",target,204)

tc099_source_modified_during_copy.tc_id = "TC099"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc091_copy_within_bucket,
    tc092_copy_between_buckets,
    tc093_copy_specific_version,
    tc094_missing_copy_source,
    tc095_source_permission_denied,
    tc096_destination_permission_denied,
    tc097_overwrite_destination,
    tc098_copy_encoded_key,
    tc099_source_modified_during_copy,
]
