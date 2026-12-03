from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc201_bucket_tag_lifecycle(ctx):
    """Bucket tag lifecycle."""
    from .standard_inputs import OBJECT_TAGS
    settings = ctx.inputs.get("settings",OBJECT_TAGS)
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        ctx.call("put_bucket_tagging",dict(target,Tagging=settings),200)
        ctx.equal(ctx.call("get_bucket_tagging",target)["TagSet"],settings["TagSet"],"Stored bucket tags")
        ctx.call("delete_bucket_tagging",target,200)
        ctx.call("get_bucket_tagging",target,404,"NoSuchTagSet")

tc201_bucket_tag_lifecycle.tc_id = "TC201"

def tc204_invalid_or_denied_tags(ctx):
    """Invalid or denied tags."""
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        tags = [{"Key": "duplicate", "Value": "one"}, {"Key": "duplicate", "Value": "two"}]
        ctx.call("put_bucket_tagging", dict(target, Tagging={"TagSet": tags}),
                 400, "MalformedXML", "Cannot provide multiple Tags with the same key")
        ctx.call("get_bucket_tagging", target, 404, "NoSuchTagSet")


tc204_invalid_or_denied_tags.tc_id = "TC204"

def tc207_replace_tags_at_limits(ctx):
    """Replace tags at limits."""
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        tags = [{"Key": f"fixture-{i}", "Value": "old"} for i in range(50)]
        ctx.call("put_bucket_tagging", dict(target, Tagging={"TagSet": tags}), 200)
        saved = ctx.call("get_bucket_tagging", target)["TagSet"]
        ctx.equal(sorted(saved, key=lambda tag: tag["Key"]),
                  sorted(tags, key=lambda tag: tag["Key"]), "All 50 bucket tags")
        replacement = [{"Key": "fixture", "Value": "new"}]
        ctx.call("put_bucket_tagging", dict(target, Tagging={"TagSet": replacement}), 200)
        ctx.equal(ctx.call("get_bucket_tagging", target)["TagSet"], replacement, "Tag set replacement")


tc207_replace_tags_at_limits.tc_id = "TC207"

def tc245_bucket_versus_object_tags(ctx):
    """Bucket versus object tags."""
    from .standard_inputs import OBJECT_TAGS, REPLACEMENT_TAGS
    with ctx.bucket() as bucket, ctx.object(bucket) as (obj, _):
        target = {"Bucket": bucket}
        bucket_tags = {"TagSet": ctx.inputs.get("bucket_tags", OBJECT_TAGS["TagSet"])}
        object_tags = {"TagSet": ctx.inputs.get("object_tags", REPLACEMENT_TAGS["TagSet"])}
        ctx.call("put_bucket_tagging", dict(target, Tagging=bucket_tags), 200)
        ctx.equal(ctx.call("get_bucket_tagging", target)["TagSet"], bucket_tags["TagSet"],
                  "Saved bucket tags")
        ctx.call("put_object_tagging", dict(obj, Tagging=object_tags))
        ctx.equal(ctx.call("get_object_tagging", obj)["TagSet"], object_tags["TagSet"],
                  "Saved object tags")
        ctx.call("delete_bucket_tagging", target, 200)
        ctx.call("get_bucket_tagging", target, 404, "NoSuchTagSet")
        ctx.equal(ctx.call("get_object_tagging", obj)["TagSet"], object_tags["TagSet"],
                  "Object tags after deleting bucket tags")


tc245_bucket_versus_object_tags.tc_id = "TC245"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc201_bucket_tag_lifecycle,
    tc204_invalid_or_denied_tags,
    tc207_replace_tags_at_limits,
    tc245_bucket_versus_object_tags,
]
