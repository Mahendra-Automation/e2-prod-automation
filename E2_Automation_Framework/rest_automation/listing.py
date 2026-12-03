from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc109_list_known_inventory(ctx):
    """List known inventory."""
    with ctx.bucket() as bucket:
        ctx.equal(ctx.call("list_objects_v2", {"Bucket":bucket})["KeyCount"],0,"Bucket should be empty")
        with ctx.object(bucket) as (params, _):
            for op in ("list_objects","list_objects_v2"):
                reply = ctx.call(op,{"Bucket":bucket})
                ctx.equal([r["Key"] for r in reply["Contents"]],[params["Key"]],"Inventory mismatch")

tc109_list_known_inventory.tc_id = "TC109"

def tc110_filter_by_prefix_and_delimiter(ctx):
    """Filter by prefix and delimiter."""
    with ctx.bucket() as bucket, ctx.object(bucket,key="scope/direct"), ctx.object(bucket,key="scope/sub/file"), ctx.object(bucket,key="other/file"):
        page = ctx.call("list_objects_v2",{"Bucket":bucket,"Prefix":"scope/","Delimiter":"/"})
        ctx.equal([v["Key"] for v in page["Contents"]],["scope/direct"],"Incorrect direct keys")
        ctx.equal([v["Prefix"] for v in page["CommonPrefixes"]],["scope/sub/"],"Incorrect common prefixes")

tc110_filter_by_prefix_and_delimiter.tc_id = "TC110"

def tc111_traverse_all_pages(ctx):
    """Traverse all pages."""
    from contextlib import ExitStack
    with ctx.bucket() as bucket, ExitStack() as owned:
        keys = ["page/first","page/second","page/third"]
        for key in keys:
            owned.enter_context(ctx.object(bucket,key=key))
        params = {"Bucket":bucket,"MaxKeys":1,"Prefix":"page/"}
        found = []
        tokens = set()
        while True:
            page = ctx.call("list_objects_v2",params)
            found.extend(item["Key"] for item in page.get("Contents",[]))
            if not page["IsTruncated"]:
                break
            token = page["NextContinuationToken"]
            ctx.equal(token in tokens,False,"Continuation token repeated")
            tokens.add(token)
            params["ContinuationToken"] = token
        ctx.equal(sorted(found),sorted(keys),"Pagination omitted or duplicated keys")

tc111_traverse_all_pages.tc_id = "TC111"

def tc112_list_permission_denied(ctx):
    """List permission denied."""
    with ctx.restricted_client("upload_only") as use, ctx.bucket() as bucket, ctx.object(bucket):
        with use():
            ctx.call("list_objects_v2",{"Bucket":bucket},403,"AccessDenied")

tc112_list_permission_denied.tc_id = "TC112"

def tc113_invalid_continuation_token(ctx):
    """Invalid continuation token."""
    with ctx.bucket() as bucket, ctx.object(bucket):
        ctx.call("list_objects_v2", {"Bucket":bucket, "ContinuationToken":"not-a-valid-token"}, 400, "InvalidArgument")

tc113_invalid_continuation_token.tc_id = "TC113"

def tc114_invalid_list_parameter(ctx):
    """Invalid list parameter."""
    with ctx.bucket() as bucket:
        ctx.call("list_objects_v2", {"Bucket":bucket, "MaxKeys":-1}, 400, "InvalidArgument")

tc114_invalid_list_parameter.tc_id = "TC114"

def tc115_empty_and_single_key_listings(ctx):
    """Empty and single key listings."""
    with ctx.bucket() as bucket:
        ctx.equal(ctx.call("list_objects_v2", {"Bucket":bucket})["KeyCount"],0,"Bucket should be empty")
        with ctx.object(bucket) as (params, _):
            for op in ("list_objects","list_objects_v2"):
                reply = ctx.call(op,{"Bucket":bucket})
                ctx.equal([r["Key"] for r in reply["Contents"]],[params["Key"]],"Inventory mismatch")

tc115_empty_and_single_key_listings.tc_id = "TC115"

def tc116_page_size_boundaries(ctx):
    """Page size boundaries."""
    with ctx.bucket() as bucket, ctx.object(bucket):
        for limit, expected in ((0, 0), (1, 1), (1000, 1)):
            reply = ctx.call("list_objects_v2", {"Bucket":bucket, "MaxKeys":limit})
            ctx.equal(reply["KeyCount"], expected, f"KeyCount with MaxKeys={limit}")

tc116_page_size_boundaries.tc_id = "TC116"

def tc117_listing_during_mutation(ctx):
    """Listing during mutation."""
    from contextlib import ExitStack
    with ctx.bucket() as bucket, ExitStack() as objects:
        objects.enter_context(ctx.object(bucket, key="a"))
        objects.enter_context(ctx.object(bucket, key="c"))
        first = ctx.call("list_objects_v2", {"Bucket":bucket,"MaxKeys":1})
        ctx.equal([entry["Key"] for entry in first["Contents"]], ["a"], "First page")
        objects.enter_context(ctx.object(bucket, key="d"))
        second = ctx.call("list_objects_v2", {"Bucket":bucket,"ContinuationToken":first["NextContinuationToken"]})
        ctx.equal([entry["Key"] for entry in second["Contents"]], ["c", "d"], "Listing reflects newly written key")

tc117_listing_during_mutation.tc_id = "TC117"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc109_list_known_inventory,
    tc110_filter_by_prefix_and_delimiter,
    tc111_traverse_all_pages,
    tc112_list_permission_denied,
    tc113_invalid_continuation_token,
    tc114_invalid_list_parameter,
    tc115_empty_and_single_key_listings,
    tc116_page_size_boundaries,
    tc117_listing_during_mutation,
]
