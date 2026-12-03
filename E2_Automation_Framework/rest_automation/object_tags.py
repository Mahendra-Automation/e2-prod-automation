from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc118_write_and_read_tags(ctx):
    """Write and read tags."""
    from .standard_inputs import OBJECT_TAGS
    tags = ctx.inputs.get("settings", OBJECT_TAGS)
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        ctx.call("put_object_tagging", dict(target, Tagging=tags))
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"], tags["TagSet"], "Stored tag set")

tc118_write_and_read_tags.tc_id = "TC118"

def tc119_replace_tag_set(ctx):
    """Replace tag set."""
    from .standard_inputs import OBJECT_TAGS, REPLACEMENT_TAGS
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        ctx.call("put_object_tagging", dict(target, Tagging=ctx.inputs.get("settings", OBJECT_TAGS)))
        replacement = ctx.inputs.get("replacement", REPLACEMENT_TAGS)
        ctx.call("put_object_tagging", dict(target, Tagging=replacement))
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"], replacement["TagSet"], "Replacement tag set")

tc119_replace_tag_set.tc_id = "TC119"

def tc120_delete_version_tags(ctx):
    """Delete version tags."""
    from .fixtures import revisions
    from .standard_inputs import OBJECT_TAGS
    with revisions(ctx) as (key, versions):
        target=dict(key,VersionId=versions[0])
        ctx.call("put_object_tagging", dict(target, Tagging=OBJECT_TAGS))
        ctx.call("delete_object_tagging",target,204)
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"], [], "Version tags were removed")

tc120_delete_version_tags.tc_id = "TC120"

def tc121_malformed_tag_xml(ctx):
    """Malformed tag XML."""
    from .wire import signed_case_request
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        signed_case_request(ctx, "PUT", f"/{bucket}/{target['Key']}?tagging", body=b"<Tagging><TagSet>",
                            status=400, error="MalformedXML")
        ctx.equal(ctx.call("get_object_tagging", target).get("TagSet"), [], "Invalid XML leaves tags empty")

tc121_malformed_tag_xml.tc_id = "TC121"

def tc122_tag_permission_denied(ctx):
    """Tag permission denied."""
    from .standard_inputs import OBJECT_TAGS
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket, ctx.object(bucket) as (target,_):
        with use():
            ctx.call("put_object_tagging",dict(target,Tagging=OBJECT_TAGS),403,"AccessDenied")
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"],[],"Denied tag write left tags unchanged")

tc122_tag_permission_denied.tc_id = "TC122"

def tc123_duplicate_tag_keys(ctx):
    """Duplicate tag keys."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        tags = {"TagSet":[{"Key":"duplicate","Value":"one"},{"Key":"duplicate","Value":"two"}]}
        ctx.call("put_object_tagging",dict(target,Tagging=tags),400,"InvalidTag")
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"], [], "Invalid update changed tags")

tc123_duplicate_tag_keys.tc_id = "TC123"

def tc124_tag_count_limits(ctx):
    """Tag count limits."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        tags = [{"Key": f"fixture-{i}", "Value": "value"} for i in range(10)]
        ctx.call("put_object_tagging", dict(target, Tagging={"TagSet": tags}))
        before = ctx.call("get_object_tagging", target)["TagSet"]
        ctx.equal(sorted(before, key=lambda tag: tag["Key"]), tags, "Ten tags stored")
        too_many_tags = tags + [{"Key": "extra", "Value": "value"}]
        ctx.call("put_object_tagging", dict(target, Tagging={"TagSet": too_many_tags}),
                 400, "BadRequest", "Tags cannot be more than 10")
        after = ctx.call("get_object_tagging", target)["TagSet"]
        ctx.equal(sorted(after, key=lambda tag: tag["Key"]), tags,
                  "Original ten tag keys and values after the rejected update")


tc124_tag_count_limits.tc_id = "TC124"

def tc125_tag_length_and_unicode(ctx):
    """Tag length and Unicode."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (target, _):
        tags = {"TagSet":[{"Key":"k"*127+"é","Value":"v"*255+"界"}]}
        ctx.call("put_object_tagging",dict(target, Tagging=tags))
        ctx.equal(ctx.call("get_object_tagging",target)["TagSet"], tags["TagSet"], "Unicode tag at character limits")

tc125_tag_length_and_unicode.tc_id = "TC125"

def tc126_version_tag_isolation(ctx):
    """Version tag isolation."""
    from .fixtures import revisions
    from .standard_inputs import OBJECT_TAGS
    with revisions(ctx) as (target, versions):
        tagged, untagged = (dict(target,VersionId=version) for version in versions)
        ctx.call("put_object_tagging",dict(tagged,Tagging=OBJECT_TAGS))
        ctx.equal(ctx.call("get_object_tagging",tagged)["TagSet"],OBJECT_TAGS["TagSet"],"Older version tags")
        ctx.equal(ctx.call("get_object_tagging",untagged)["TagSet"],[],"Latest version must stay untagged")

tc126_version_tag_isolation.tc_id = "TC126"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc118_write_and_read_tags,
    tc119_replace_tag_set,
    tc120_delete_version_tags,
    tc121_malformed_tag_xml,
    tc122_tag_permission_denied,
    tc123_duplicate_tag_keys,
    tc124_tag_count_limits,
    tc125_tag_length_and_unicode,
    tc126_version_tag_isolation,
]
