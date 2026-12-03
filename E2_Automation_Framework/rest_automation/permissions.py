from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc010_read_only_key_reads(ctx):
    """Read only key reads."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use():
            ctx.compare_file(target,"upload_primary.bin")

tc010_read_only_key_reads.tc_id = "TC010"

def tc011_upload_only_key_writes(ctx):
    """Upload only key writes."""
    with ctx.restricted_client("upload_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use(), upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object",dict(target,Body=body))
        ctx.compare_file(target,"upload_replacement.bin")

tc011_upload_only_key_writes.tc_id = "TC011"

def tc012_assigned_bucket_access(ctx):
    """Assigned bucket access."""
    target={"Bucket":ctx.setting("assigned_bucket")}
    with ctx.restricted_client("assigned_bucket") as use, use():
        ctx.call("head_bucket",target)

tc012_assigned_bucket_access.tc_id = "TC012"

def tc013_read_only_key_cannot_upload(ctx):
    """Read only key cannot upload."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use(), upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object",dict(target,Body=body),403,"AccessDenied")
        ctx.compare_file(target,"upload_primary.bin")

tc013_read_only_key_cannot_upload.tc_id = "TC013"

def tc014_upload_only_key_cannot_read(ctx):
    """Upload only key cannot read."""
    with ctx.restricted_client("upload_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use():
            ctx.call("get_object",target,403,"AccessDenied")

tc014_upload_only_key_cannot_read.tc_id = "TC014"

def tc015_unassigned_bucket_denied(ctx):
    """Unassigned bucket denied."""
    with ctx.restricted_client("assigned_bucket") as use, ctx.bucket() as bucket:
        ctx.call("head_bucket",{"Bucket":bucket})
        with use():
            ctx.call("head_bucket",{"Bucket":bucket},403,"403")

tc015_unassigned_bucket_denied.tc_id = "TC015"

def tc017_cross_region_endpoint_selection(ctx):
    """Cross region endpoint selection."""
    from .config import populated_regions
    from .case_context import RestContext
    others = [r for r in populated_regions(ctx.config) if r != ctx.region]
    other = ctx.inputs.get("other_region") or next(iter(others), None)
    if other not in others:
        raise Blocked("TC017 needs a second region with configured regional credentials")
    peer = RestContext(other, ctx.case_id, ctx.config, {})
    peer.exchanges, peer.history, peer.log_secrets = ctx.exchanges, ctx.history, ctx.log_secrets
    peer.logger, peer.case_module = ctx.logger, ctx.case_module
    from urllib.parse import urlsplit
    try:
        with ctx.bucket() as bucket:
            ctx.call("head_bucket", {"Bucket": bucket})
        for regional in (ctx, peer):
            offset = len(ctx.exchanges)
            reply = regional.call("list_buckets", {})
            ctx.equal(isinstance(reply.get("Buckets"), list), True, "Regional ListBuckets response")
            expected = urlsplit(regional.config["endpoints"][regional.region]).netloc
            hosts = [urlsplit(event["url"]).netloc for event in ctx.exchanges[offset:] if "url" in event]
            ctx.equal(bool(hosts) and all(host == expected for host in hosts), True,
                      f"{regional.region} expected endpoint {expected}, observed {hosts}")
            ctx.equal(regional.client.meta.region_name, regional.config["region_codes"][regional.region],
                      "Configured signing region")
    finally:
        if peer._client is not None:
            peer._client.close()

tc017_cross_region_endpoint_selection.tc_id = "TC017"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc010_read_only_key_reads,
    tc011_upload_only_key_writes,
    tc012_assigned_bucket_access,
    tc013_read_only_key_cannot_upload,
    tc014_upload_only_key_cannot_read,
    tc015_unassigned_bucket_denied,
    tc017_cross_region_endpoint_selection,
]
