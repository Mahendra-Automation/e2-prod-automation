"""Synthetic values for AWS S3 compatibility cases."""
from base64 import b64encode
from hashlib import md5
from urllib.parse import quote

OBJECT_METADATA = {
    "ContentType": "application/octet-stream",
    "Metadata": {"fixture": "e2-s3-compatibility"},
}
OBJECT_TAGS = {"TagSet": [{"Key": "fixture", "Value": "original"}]}
REPLACEMENT_TAGS = {"TagSet": [{"Key": "fixture", "Value": "replacement"}]}
CORS_ORIGIN = "https://s3-fixture.example"
CORS_RULES = {"CORSRules": [{"AllowedOrigins": [CORS_ORIGIN], "AllowedMethods": ["GET"]}]}
LIFECYCLE_RULES = {"Rules": [{
    "ID": "expire-fixture-prefix",
    "Status": "Enabled",
    "Filter": {"Prefix": "lifecycle-fixture/"},
    "Expiration": {"Days": 1},
}]}
SSE_S3 = {"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]}


def bad_md5(data):
    checksum = md5(data, usedforsecurity=False).digest()
    return b64encode(bytes([checksum[0] ^ 1]) + checksum[1:]).decode("ascii")


def cors_preflight(ctx, bucket, origin, *, status=200, response_headers=None):
    from .requests import Requests

    url = ctx.config["endpoints"][ctx.region].rstrip("/") + "/" + quote(bucket, safe="") + "/fixture"
    with Requests(ctx) as run:
        run.data = {"preflight": {
            "params": {"url":url,"headers":{
                "Origin":origin,
                "Access-Control-Request-Method":"GET",
            }},
            "expect": {"status":status,"equals":{
                f"Headers.{key}":value for key,value in (response_headers or {}).items()
            }},
        }}
        return run.http("preflight", "OPTIONS")["Headers"]


def set_sse_s3(ctx, bucket, *, allow_customer_keys=False):
    configuration = dict(SSE_S3)
    if allow_customer_keys:
        configuration["Rules"] = [
            dict(SSE_S3["Rules"][0], BlockedEncryptionTypes={"EncryptionType": ["NONE"]})
        ]
    ctx.call("put_bucket_encryption", {"Bucket":bucket,"ServerSideEncryptionConfiguration":configuration})
