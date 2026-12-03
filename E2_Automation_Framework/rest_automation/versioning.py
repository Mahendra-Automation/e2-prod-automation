from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc145_enable_versioning(ctx):
    """Enable versioning."""
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket}
        ctx.call("put_bucket_versioning",dict(params, VersioningConfiguration={"Status":"Enabled"}))
        ctx.equal(ctx.call("get_bucket_versioning",params).get("Status"),"Enabled","Versioning did not persist")

tc145_enable_versioning.tc_id = "TC145"

def tc146_retrieve_both_revisions(ctx):
    """Retrieve both revisions."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        for vid,name in zip(versions,("upload_primary.bin","upload_replacement.bin")):
            ctx.compare_file(dict(target,VersionId=vid),name)

tc146_retrieve_both_revisions.tc_id = "TC146"

def tc147_list_latest_versions_and_markers(ctx):
    """List latest versions and markers."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        marker=ctx.call("delete_object",target,204)
        reply=ctx.call("list_object_versions",{"Bucket":target["Bucket"]})
        ctx.equal([(m["VersionId"],m["IsLatest"]) for m in reply["DeleteMarkers"]],[(marker["VersionId"],True)],"Wrong latest marker")
        ctx.equal({v["VersionId"] for v in reply["Versions"]},set(versions),"Missing versions")
        ctx.equal(any(v["IsLatest"] for v in reply["Versions"]),False,"Data version incorrectly marked latest")

tc147_list_latest_versions_and_markers.tc_id = "TC147"

def tc148_invalid_version_state(ctx):
    """Invalid version state."""
    with ctx.bucket() as bucket:
        target = {"Bucket":bucket}
        before = ctx.call("get_bucket_versioning", target).get("Status")
        ctx.call("put_bucket_versioning", dict(target, VersioningConfiguration={"Status": "Invalid"}),
                 400, "IllegalVersioningConfigurationException", "unsupported Versioning status Invalid")
        ctx.equal(ctx.call("get_bucket_versioning", target).get("Status"), before, "Invalid update changed versioning")

tc148_invalid_version_state.tc_id = "TC148"

def tc149_versioning_permission_denied(ctx):
    """Versioning permission denied."""
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket:
        target={"Bucket":bucket}
        before=ctx.call("get_bucket_versioning",target).get("Status")
        with use():
            ctx.call("put_bucket_versioning",dict(target,VersioningConfiguration={"Status":"Enabled"}),403,"AccessDenied")
        ctx.equal(ctx.call("get_bucket_versioning",target).get("Status"),before,"Denied update left versioning unchanged")

tc149_versioning_permission_denied.tc_id = "TC149"

def tc150_missing_version(ctx):
    """Missing version."""
    from .fixtures import revisions
    with revisions(ctx) as (target, versions):
        ctx.call("get_object", dict(target, VersionId=uuid4().hex), 404, "NoSuchKey")

tc150_missing_version.tc_id = "TC150"

def tc151_suspend_and_resume(ctx):
    """Suspend and resume."""
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket}
        for state in ("Enabled","Suspended","Enabled"):
            ctx.call("put_bucket_versioning",dict(params,VersioningConfiguration={"Status":state}))
            ctx.equal(ctx.call("get_bucket_versioning",params).get("Status"),state,"Unexpected versioning state")

tc151_suspend_and_resume.tc_id = "TC151"

def tc152_null_version_transitions(ctx):
    """Null version transitions."""
    with ctx.bucket() as bucket:
        bucket_params = {"Bucket":bucket}
        target = dict(bucket_params, Key="null-version.bin")
        ctx.call("put_bucket_versioning", dict(bucket_params, VersioningConfiguration={"Status":"Enabled"}))
        ctx.call("put_bucket_versioning", dict(bucket_params, VersioningConfiguration={"Status":"Suspended"}))
        try:
            with upload("upload_primary.bin").open("rb") as body:
                ctx.call("put_object", dict(target, Body=body))
            rows = ctx.call("list_object_versions", dict(bucket_params,Prefix=target["Key"]))["Versions"]
            ctx.equal([row["VersionId"] for row in rows], ["null"], "Suspended bucket version ID")
            ctx.compare_file(dict(target,VersionId="null"), "upload_primary.bin")
        finally:
            ctx.call("delete_object", dict(target,VersionId="null"), 204)

tc152_null_version_transitions.tc_id = "TC152"

def tc153_paginate_versions(ctx):
    """Paginate versions."""
    from .fixtures import revisions
    with revisions(ctx) as (target,versions):
        first=ctx.call("list_object_versions",{"Bucket":target["Bucket"],"MaxKeys":1})
        ctx.equal(first["IsTruncated"],True,"Expected truncated version list")
        second=ctx.call("list_object_versions",{"Bucket":target["Bucket"],"MaxKeys":1,"KeyMarker":first["NextKeyMarker"],"VersionIdMarker":first["NextVersionIdMarker"]})
        ctx.equal(sorted(v["VersionId"] for v in first["Versions"]+second["Versions"]),sorted(versions),"Version page boundary lost or duplicated a revision")

tc153_paginate_versions.tc_id = "TC153"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc145_enable_versioning,
    tc146_retrieve_both_revisions,
    tc147_list_latest_versions_and_markers,
    tc148_invalid_version_state,
    tc149_versioning_permission_denied,
    tc150_missing_version,
    tc151_suspend_and_resume,
    tc152_null_version_transitions,
    tc153_paginate_versions,
]
