from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc181_default_encryption_on_upload(ctx):
    """Default encryption on upload."""
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket:
        set_sse_s3(ctx,bucket)
        with ctx.object(bucket) as (target,_):
            ctx.equal(ctx.call("head_object", target).get("ServerSideEncryption"),"AES256","Default SSE-S3")

tc181_default_encryption_on_upload.tc_id = "TC181"

def tc182_customer_key_round_trip(ctx):
    """Customer key round trip."""
    from secrets import token_bytes
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket:
        set_sse_s3(ctx,bucket,allow_customer_keys=True)
        encryption={"SSECustomerAlgorithm":"AES256","SSECustomerKey":token_bytes(32)}
        with ctx.object(bucket, **encryption) as (target,_):
            ctx.compare_file(dict(target,**encryption),"upload_primary.bin")

tc182_customer_key_round_trip.tc_id = "TC182"

def tc183_remove_encryption_default(ctx):
    """Remove encryption default."""
    from .standard_inputs import SSE_S3, set_sse_s3
    with ctx.bucket() as bucket:
        params = {"Bucket": bucket}
        set_sse_s3(ctx, bucket)
        configured = ctx.call("get_bucket_encryption", params)["ServerSideEncryptionConfiguration"]
        ctx.equal(configured, SSE_S3, "Bucket encryption before deletion")
        ctx.call("delete_bucket_encryption", params, 204)
        ctx.call("get_bucket_encryption", params, 404, "ServerSideEncryptionConfigurationNotFoundError")
        with ctx.object(bucket) as (target, _):
            head = ctx.call("head_object", target)
            ctx.equal("ServerSideEncryption" in head, False,
                      "Fresh upload has no ServerSideEncryption field after deleting the bucket default")


tc183_remove_encryption_default.tc_id = "TC183"

def tc184_invalid_algorithm(ctx):
    """Invalid algorithm."""
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        missing = "ServerSideEncryptionConfigurationNotFoundError"
        ctx.call("get_bucket_encryption", target, 404, missing)
        invalid = {"Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "invalid"}}]}
        ctx.call("put_bucket_encryption", dict(target, ServerSideEncryptionConfiguration=invalid),
                 400, "MalformedXML", "Unknown SSE algorithm")
        ctx.call("get_bucket_encryption", target, 404, missing)


tc184_invalid_algorithm.tc_id = "TC184"

def tc185_missing_or_wrong_customer_key(ctx):
    """Missing or wrong customer key."""
    from secrets import token_bytes
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket:
        set_sse_s3(ctx,bucket,allow_customer_keys=True)
        encryption={"SSECustomerAlgorithm":"AES256","SSECustomerKey":token_bytes(32)}
        with ctx.object(bucket, **encryption) as (target,_):
            ctx.call("get_object",target,400,"InvalidRequest")
            ctx.compare_file(dict(target,**encryption),"upload_primary.bin")

tc185_missing_or_wrong_customer_key.tc_id = "TC185"

def tc186_bad_key_checksum(ctx):
    """Bad key checksum."""
    from base64 import b64encode
    from secrets import token_bytes
    from .standard_inputs import bad_md5, set_sse_s3
    with ctx.bucket() as bucket:
        set_sse_s3(ctx, bucket, allow_customer_keys=True)
        target = {"Bucket": bucket, "Key": "bad-key-digest.bin"}
        key = token_bytes(32)
        params = dict(target, Body=b"fixture", SSECustomerAlgorithm="AES256",
                      SSECustomerKey=b64encode(key).decode("ascii"), SSECustomerKeyMD5=bad_md5(key))
        ctx.call("put_object", params, 400, "InvalidArgument",
                 "The calculated MD5 hash of the key did not match the hash that was provided.")
        listing = ctx.call("list_objects_v2", {"Bucket": bucket, "Prefix": target["Key"]})
        ctx.equal(listing["KeyCount"], 0, "Rejected SSE-C upload left no object")


tc186_bad_key_checksum.tc_id = "TC186"

def tc187_existing_versus_new_objects(ctx):
    """Existing versus new objects."""
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket, ctx.object(bucket) as (earlier,_):
        before=ctx.call("head_object",earlier).get("ServerSideEncryption")
        set_sse_s3(ctx,bucket)
        with ctx.object(bucket) as (later,_):
            ctx.equal(ctx.call("head_object",later).get("ServerSideEncryption"),"AES256","New object encryption")
            ctx.equal(ctx.call("head_object",earlier).get("ServerSideEncryption"),before,"Existing object encryption unchanged")

tc187_existing_versus_new_objects.tc_id = "TC187"

def tc188_encrypted_multipart_and_copy(ctx):
    """Encrypted multipart and copy."""
    from secrets import token_bytes
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket:
        set_sse_s3(ctx,bucket,allow_customer_keys=True)
        key=token_bytes(32)
        encryption={"SSECustomerAlgorithm":"AES256","SSECustomerKey":key}
        target={"Bucket":bucket,"Key":"encrypted-multipart"}
        copied={"Bucket":bucket,"Key":"encrypted-copy"}
        initiated=ctx.call("create_multipart_upload",dict(target,**encryption))
        active=dict(target,UploadId=initiated["UploadId"])
        completed=False
        try:
            with upload("upload_primary.bin").open("rb") as data:
                part=ctx.call("upload_part",dict(active,PartNumber=1,Body=data,**encryption))
            ctx.call("complete_multipart_upload",dict(active,MultipartUpload={"Parts":[{"PartNumber":1,"ETag":part["ETag"]}]},**encryption))
            completed=True
            ctx.compare_file(dict(target,**encryption),"upload_primary.bin")
            ctx.call("copy_object",dict(copied,CopySource=target,CopySourceSSECustomerAlgorithm="AES256",
                                       CopySourceSSECustomerKey=key,**encryption))
            ctx.compare_file(dict(copied,**encryption),"upload_primary.bin")
        finally:
            if not completed:
                ctx.call("abort_multipart_upload",active,204)
            ctx.call("delete_object",target,204)
            ctx.call("delete_object",copied,204)

tc188_encrypted_multipart_and_copy.tc_id = "TC188"

def tc189_override_default_encryption(ctx):
    """Override default encryption."""
    from secrets import token_bytes
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket:
        set_sse_s3(ctx,bucket,allow_customer_keys=True)
        encryption={"SSECustomerAlgorithm":"AES256","SSECustomerKey":token_bytes(32)}
        with ctx.object(bucket, **encryption) as (target,_):
            metadata=ctx.call("head_object",dict(target,**encryption))
            ctx.equal(metadata.get("SSECustomerAlgorithm"),"AES256","Explicit SSE-C overrides SSE-S3 default")

tc189_override_default_encryption.tc_id = "TC189"

def tc244_invalid_update_preserves_encryption(ctx):
    """Invalid update preserves encryption."""
    from .standard_inputs import set_sse_s3
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        set_sse_s3(ctx,bucket)
        before=ctx.call("get_bucket_encryption",target)["ServerSideEncryptionConfiguration"]
        invalid={"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"invalid"}}]}
        ctx.call("put_bucket_encryption", dict(target, ServerSideEncryptionConfiguration=invalid),
                 400, "MalformedXML", "Unknown SSE algorithm")
        ctx.equal(ctx.call("get_bucket_encryption",target)["ServerSideEncryptionConfiguration"],before,"Invalid update changed encryption")

tc244_invalid_update_preserves_encryption.tc_id = "TC244"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc181_default_encryption_on_upload,
    tc182_customer_key_round_trip,
    tc183_remove_encryption_default,
    tc184_invalid_algorithm,
    tc185_missing_or_wrong_customer_key,
    tc186_bad_key_checksum,
    tc187_existing_versus_new_objects,
    tc188_encrypted_multipart_and_copy,
    tc189_override_default_encryption,
    tc244_invalid_update_preserves_encryption,
]
