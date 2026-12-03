from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, CheckFailed, upload
from .bucket_names import new_bucket_name
from .naming_inputs import ENCODED_KEY, KEY_LIMIT, KEY_VARIANTS, PATH_KEYS, SPACE_KEY, UNICODE_KEY


def tc055_key_with_spaces(ctx):
    """Key with spaces."""
    filename = "upload_primary.bin"
    with ctx.bucket() as bucket, ctx.object(bucket, filename, key=ctx.inputs.get("key", SPACE_KEY)) as (params, _):
        ctx.call("head_object", params)
        ctx.compare_file(params, filename)

tc055_key_with_spaces.tc_id = "TC055"

def tc056_unicode_key(ctx):
    """Unicode key."""
    filename = "upload_primary.bin"
    with ctx.bucket() as bucket, ctx.object(bucket, filename, key=ctx.inputs.get("key", UNICODE_KEY)) as (params, _):
        ctx.call("head_object", params)
        ctx.compare_file(params, filename)

tc056_unicode_key.tc_id = "TC056"

def tc057_reserved_characters(ctx):
    """Reserved characters."""
    filename = "upload_primary.bin"
    with ctx.bucket() as bucket, ctx.object(bucket, filename, key=ctx.inputs.get("key", ENCODED_KEY)) as (params, _):
        ctx.call("head_object", params)
        ctx.compare_file(params, filename)

tc057_reserved_characters.tc_id = "TC057"

def tc058_oversize_key(ctx):
    """Oversize key."""
    with ctx.bucket() as bucket:
        key = "\u00e9" * (KEY_LIMIT // 2) + "a"
        with upload("upload_primary.bin").open("rb") as body:
            ctx.call("put_object", {"Bucket": bucket, "Key": key, "Body": body}, 400, "KeyTooLongError")

tc058_oversize_key.tc_id = "TC058"

def tc059_malformed_url_encoding(ctx):
    """Malformed URL encoding."""
    from .wire import signed_case_request
    with ctx.bucket() as bucket:
        signed_case_request(ctx, "GET", f"/{bucket}/invalid-%ZZ", status=400)

tc059_malformed_url_encoding.tc_id = "TC059"

def tc060_missing_sdk_key_argument(ctx):
    """Missing SDK Key argument."""
    from botocore.exceptions import ParamValidationError

    bucket = new_bucket_name(ctx.config["region_codes"][ctx.region])
    try:
        ctx.client.put_object(Bucket=bucket)
    except ParamValidationError as exc:
        if 'Missing required parameter in input: "Key"' not in str(exc):
            raise
        ctx.code = "SDK_VALIDATION"
        ctx.message = "SDK rejected missing Key before sending HTTP"
        return
    raise CheckFailed("SDK_VALIDATION", "Expected SDK to reject missing Key")

tc060_missing_sdk_key_argument.tc_id = "TC060"

def tc061_maximum_key_length(ctx):
    """Maximum key length."""
    with ctx.bucket() as bucket:
        for key in ("a" * KEY_LIMIT, "\u00e9" * (KEY_LIMIT // 2)):
            with ctx.object(bucket, key=key) as (params, _):
                ctx.compare_file(params, "upload_primary.bin")

tc061_maximum_key_length.tc_id = "TC061"

def tc062_case_and_normalization_variants(ctx):
    """Case and normalization variants."""
    from contextlib import ExitStack
    keys=ctx.inputs.get("distinct_keys", KEY_VARIANTS)
    ctx.equal(len(set(keys)),len(keys),"Supply distinct Unicode/case variants")
    with ctx.bucket() as bucket, ExitStack() as owned:
        for i,key in enumerate(keys):
            name=("upload_primary.bin","upload_replacement.bin")[i%2]
            owned.enter_context(ctx.object(bucket,name,key))
        actual=ctx.call("list_objects_v2",{"Bucket":bucket})
        ctx.equal(sorted(r["Key"] for r in actual["Contents"]),sorted(keys),"Key variants were normalized")
        for i,key in enumerate(keys):
            ctx.compare_file({"Bucket":bucket,"Key":key},("upload_primary.bin","upload_replacement.bin")[i%2])

tc062_case_and_normalization_variants.tc_id = "TC062"

def tc063_preserve_slashes_and_spaces(ctx):
    """Preserve slashes and spaces."""
    with ctx.bucket() as bucket:
        for key in ctx.inputs.get("keys", PATH_KEYS):
            with ctx.object(bucket,key=key) as (params,_):
                ctx.compare_file(params,"upload_primary.bin")
                listing=ctx.call("list_objects_v2",{"Bucket":bucket})
                ctx.equal(listing["Contents"][0]["Key"],key,"Key was normalized")

tc063_preserve_slashes_and_spaces.tc_id = "TC063"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc055_key_with_spaces,
    tc056_unicode_key,
    tc057_reserved_characters,
    tc058_oversize_key,
    tc059_malformed_url_encoding,
    tc060_missing_sdk_key_argument,
    tc061_maximum_key_length,
    tc062_case_and_normalization_variants,
    tc063_preserve_slashes_and_spaces,
]
