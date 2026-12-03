"""Disposable fixtures limited to a newly created per-case bucket."""
from contextlib import contextmanager, ExitStack
from sys import exc_info
from uuid import uuid4
from case_runtime import upload
from run_logging import safe_message


def race(ctx, first, second):
    """Run two operations on a case-owned resource and return both outcomes."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from botocore.exceptions import ClientError

    client = ctx.client
    gate = Barrier(2)

    def invoke(operation, params):
        gate.wait(timeout=15)
        try:
            response = getattr(client, operation)(**params)
        except ClientError as exc:
            response = exc.response
        status = response["ResponseMetadata"]["HTTPStatusCode"]
        return status, response.get("Error", {}).get("Code"), response

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(invoke, *operation) for operation in (first, second)]
        return tuple(future.result() for future in jobs)

@contextmanager
def revisions(ctx, filenames=("upload_primary.bin","upload_replacement.bin")):
    with ctx.bucket() as bucket:
        params={"Bucket":bucket}
        ctx.call("put_bucket_versioning",dict(params,VersioningConfiguration={"Status":"Enabled"}))
        key="versions/"+uuid4().hex
        target=dict(params,Key=key)
        versions=[]
        try:
            for name in filenames:
                with upload(name).open("rb") as body:
                    result=ctx.call("put_object",dict(target,Body=body))
                ctx.equal(bool(result.get("VersionId")),True,"PUT omitted version ID")
                versions.append(result["VersionId"])
            ctx.equal(len(set(versions)),len(filenames),"Duplicate version IDs")
            yield target,versions
        finally:
            case_error = exc_info()[1]
            try:
                # Only our generated key, in the newly created bucket.
                listing=ctx.call("list_object_versions",dict(params,Prefix=key))
                for item in listing.get("Versions",[])+listing.get("DeleteMarkers",[]):
                    if item["Key"]==key:
                        ctx.call("delete_object",dict(target,VersionId=item["VersionId"]),204)
            except Exception as cleanup_error:
                if case_error is None:
                    raise
                logger = getattr(ctx, "logger", None)
                if logger:
                    logger.error("%s | version cleanup failed after case failure | %s",
                                 ctx.case_id, safe_message(str(cleanup_error), ctx.log_secrets))

@contextmanager
def multipart(ctx):
    with ctx.bucket() as bucket:
        target={"Bucket":bucket,"Key":"multipart/"+uuid4().hex}
        uid=ctx.call("create_multipart_upload",target)["UploadId"]
        active=dict(target,UploadId=uid)
        try:
            yield target,active
        finally:
            current=ctx.call("list_multipart_uploads",{"Bucket":bucket})
            if uid in [u["UploadId"] for u in current.get("Uploads",[])]:
                ctx.call("abort_multipart_upload",active,204)
            ctx.call("delete_object",target,204)

def part(ctx,active,number,body):
    reply=ctx.call("upload_part",dict(active,PartNumber=number,Body=body))
    return {"PartNumber":number,"ETag":reply["ETag"]}


@contextmanager
def locked_versions(ctx, count=1):
    """Create Object Lock versions without bucket-default retention."""
    with ctx.bucket(ObjectLockEnabledForBucket=True) as bucket:
        target = {"Bucket":bucket,"Key":"legal-hold/"+uuid4().hex}
        versions = []
        try:
            for _ in range(count):
                with upload("upload_primary.bin").open("rb") as body:
                    reply = ctx.call("put_object", dict(target,Body=body))
                versions.append(dict(target,VersionId=reply["VersionId"]))
            yield versions
        finally:
            for version in versions:
                ctx.call("put_object_legal_hold",dict(version,LegalHold={"Status":"OFF"}))
                ctx.call("delete_object",version,204)
