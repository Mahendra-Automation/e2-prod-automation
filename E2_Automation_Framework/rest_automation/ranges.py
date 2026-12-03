from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc082_middle_byte_range(ctx):
    """Middle byte range."""
    size = upload("upload_primary.bin").stat().st_size
    if size < 3:
        raise Blocked("Supply upload_primary.bin with at least three bytes")
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        for header, offset, length in [("bytes=1-2",1,2)]:
            response = ctx.call("get_object", dict(params, Range=header), 206)
            with closing(response["Body"]) as body, upload("upload_primary.bin").open("rb") as source:
                source.seek(offset)
                ctx.equal(body.read(), source.read(length), "Range bytes mismatch")

tc082_middle_byte_range.tc_id = "TC082"

def tc083_suffix_range(ctx):
    """Suffix range."""
    size = upload("upload_primary.bin").stat().st_size
    if size < 3:
        raise Blocked("Supply upload_primary.bin with at least three bytes")
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        for header, offset, length in [("bytes=-2",size-2,2)]:
            response = ctx.call("get_object", dict(params, Range=header), 206)
            with closing(response["Body"]) as body, upload("upload_primary.bin").open("rb") as source:
                source.seek(offset)
                ctx.equal(body.read(), source.read(length), "Range bytes mismatch")

tc083_suffix_range.tc_id = "TC083"

def tc084_conditional_read_succeeds(ctx):
    """Conditional read succeeds."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, result):
        ctx.compare_file(dict(params, IfMatch=result["ETag"]), "upload_primary.bin")

tc084_conditional_read_succeeds.tc_id = "TC084"

def tc085_range_beyond_eof(ctx):
    """Range beyond EOF."""
    size = upload("upload_primary.bin").stat().st_size
    if size < 3:
        raise Blocked("Supply upload_primary.bin with at least three bytes")
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        ctx.call("get_object", dict(params, Range=f"bytes={size}-"), 416, "InvalidRange")

tc085_range_beyond_eof.tc_id = "TC085"

def tc086_malformed_range(ctx):
    """Malformed range."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        ctx.call("get_object", dict(target, Range="bytes=9-3"), 416, "InvalidRange")

tc086_malformed_range.tc_id = "TC086"

def tc087_conditional_read_fails(ctx):
    """Conditional read fails."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, result):
        ctx.call("get_object",dict(params, IfNoneMatch=result["ETag"]),304)
        ctx.compare_file(params,"upload_primary.bin")

tc087_conditional_read_fails.tc_id = "TC087"

def tc088_first_and_last_byte(ctx):
    """First and last byte."""
    size = upload("upload_primary.bin").stat().st_size
    if size < 3:
        raise Blocked("Supply upload_primary.bin with at least three bytes")
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        for header, offset, length in [("bytes=0-0",0,1),(f"bytes={size-1}-",size-1,1)]:
            response = ctx.call("get_object", dict(params, Range=header), 206)
            with closing(response["Body"]) as body, upload("upload_primary.bin").open("rb") as source:
                source.seek(offset)
                ctx.equal(body.read(), source.read(length), "Range bytes mismatch")

tc088_first_and_last_byte.tc_id = "TC088"

def tc089_range_beyond_last_byte(ctx):
    """Range beyond last byte."""
    size = upload("upload_primary.bin").stat().st_size
    if size < 3:
        raise Blocked("Supply upload_primary.bin with at least three bytes")
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, _):
        for header, offset, length in [(f"bytes={size-1}-{size+5}",size-1,1)]:
            response = ctx.call("get_object", dict(params, Range=header), 206)
            with closing(response["Body"]) as body, upload("upload_primary.bin").open("rb") as source:
                source.seek(offset)
                ctx.equal(body.read(), source.read(length), "Range bytes mismatch")

tc089_range_beyond_last_byte.tc_id = "TC089"

def tc090_range_with_version(ctx):
    """Range with version."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        reply=ctx.call("get_object",dict(target,VersionId=versions[0],Range="bytes=0-0"),206)
        with closing(reply["Body"]) as body, upload("upload_primary.bin").open("rb") as source:
            ctx.equal(body.read(),source.read(1),"Wrong range of requested version")

tc090_range_with_version.tc_id = "TC090"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc082_middle_byte_range,
    tc083_suffix_range,
    tc084_conditional_read_succeeds,
    tc085_range_beyond_eof,
    tc086_malformed_range,
    tc087_conditional_read_fails,
    tc088_first_and_last_byte,
    tc089_range_beyond_last_byte,
    tc090_range_with_version,
]
