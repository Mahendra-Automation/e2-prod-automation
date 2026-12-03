from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc001_valid_regional_credentials(ctx):
    """Valid regional credentials."""
    reply = ctx.call("list_buckets", {})
    ctx.equal(isinstance(reply["Buckets"], list), True, "Missing bucket list")

tc001_valid_regional_credentials.tc_id = "TC001"

def tc002_signed_listing_with_query_parameters(ctx):
    """Signed listing with query parameters."""
    with ctx.bucket() as bucket, ctx.object(bucket,key="prefix/item"):
        response=ctx.call("list_objects_v2", {"Bucket":bucket,"Prefix":"prefix/","MaxKeys":1})
        ctx.equal([r["Key"] for r in response["Contents"]],["prefix/item"],"Signed query returned wrong keys")

tc002_signed_listing_with_query_parameters.tc_id = "TC002"

def tc003_signed_upload_with_payload_hash(ctx):
    """Signed upload with payload hash."""
    from .requests import Requests
    from .wire import raw_request

    with ctx.bucket() as bucket:
        target = {"Bucket": bucket, "Key": "signed-content.bin"}
        with Requests(ctx) as run:
            run.data = {"signed": {
                "params": {"path": f"/{bucket}/signed-content.bin", "body": {"file": "upload_primary.bin"}},
                "expect": {"status": 200},
            }}
            raw_request(run, "signed", "PUT", "standard")
        try:
            ctx.compare_file(target, "upload_primary.bin")
        finally:
            ctx.call("delete_object", target, 204)

tc003_signed_upload_with_payload_hash.tc_id = "TC003"

def tc004_invalid_access_key(ctx):
    """Invalid access key."""
    from contextlib import closing
    from .s3_client import client_for
    creds = dict(ctx.config["credentials"][ctx.region])
    creds["accesskey"] = "INVALID" + uuid4().hex[:13].upper()
    with closing(client_for(ctx.region, credentials=creds, config=ctx.config)) as invalid:
        ctx.attach_trace(invalid)
        ctx.call("list_buckets", {}, 403, "InvalidAccessKeyId", client=invalid)

tc004_invalid_access_key.tc_id = "TC004"

def tc005_wrong_signing_secret(ctx):
    """Wrong signing secret."""
    from contextlib import closing
    from .s3_client import client_for
    creds = dict(ctx.config["credentials"][ctx.region])
    creds["secret key"] = uuid4().hex
    with closing(client_for(ctx.region, credentials=creds, config=ctx.config)) as invalid:
        ctx.attach_trace(invalid)
        ctx.call("list_buckets", {}, 403, "SignatureDoesNotMatch", client=invalid)

tc005_wrong_signing_secret.tc_id = "TC005"

def tc006_changed_payload_after_signing(ctx):
    """Changed payload after signing."""
    from .wire import signed_case_request
    with ctx.bucket() as bucket:
        body = upload("upload_primary.bin").read_bytes()
        signed_case_request(ctx, "PUT", f"/{bucket}/checksum.bin", body=body, variant="change_body",
                            status=400, error="XAmzContentSHA256Mismatch")
        ctx.call("head_object", {"Bucket": bucket, "Key": "checksum.bin"}, 404, "404")

tc006_changed_payload_after_signing.tc_id = "TC006"

def tc007_clock_skew_boundary(ctx):
    """Clock skew boundary."""
    from datetime import datetime, timedelta, timezone
    from .wire import signed_case_request
    for minutes, status, error in [(14, 200, None), (16, 403, "RequestTimeTooSkewed")]:
        when = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        signed_case_request(ctx, "GET", "/", status=status, error=error, variant="clock", timestamp=when)

tc007_clock_skew_boundary.tc_id = "TC007"

def tc008_signed_encoded_key(ctx):
    """Signed encoded key."""
    from .naming_inputs import ENCODED_KEY
    with ctx.bucket() as bucket, ctx.object(bucket, key=ENCODED_KEY) as (params, _):
        ctx.compare_file(params, "upload_primary.bin")

tc008_signed_encoded_key.tc_id = "TC008"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc001_valid_regional_credentials,
    tc002_signed_listing_with_query_parameters,
    tc003_signed_upload_with_payload_hash,
    tc004_invalid_access_key,
    tc005_wrong_signing_secret,
    tc006_changed_payload_after_signing,
    tc007_clock_skew_boundary,
    tc008_signed_encoded_key,
]
