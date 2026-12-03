from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc190_save_and_read_rules(ctx):
    """Save and read rules."""
    from .standard_inputs import LIFECYCLE_RULES
    settings=ctx.inputs.get("settings",LIFECYCLE_RULES)
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        ctx.call("put_bucket_lifecycle_configuration",dict(target,LifecycleConfiguration=settings))
        try:
            ctx.equal(ctx.call("get_bucket_lifecycle_configuration",target)["Rules"],settings["Rules"],"Stored lifecycle rules")
        finally:
            ctx.call("delete_bucket_lifecycle",target,204)

tc190_save_and_read_rules.tc_id = "TC190"

def tc191_edit_disable_delete_rule(ctx):
    """Edit disable delete rule."""
    from .standard_inputs import LIFECYCLE_RULES
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        rule=LIFECYCLE_RULES["Rules"][0]
        try:
            for update in (rule,dict(rule,Expiration={"Days":2}),dict(rule,Status="Disabled")):
                ctx.call("put_bucket_lifecycle_configuration",dict(target,LifecycleConfiguration={"Rules":[update]}))
                ctx.equal(ctx.call("get_bucket_lifecycle_configuration",target)["Rules"],[update],"Lifecycle update")
        finally:
            ctx.call("delete_bucket_lifecycle",target,204)
        ctx.call("get_bucket_lifecycle_configuration",target,404,"NoSuchLifecycleConfiguration")

tc191_edit_disable_delete_rule.tc_id = "TC191"

def tc193_malformed_filter(ctx):
    """Malformed filter."""
    from .standard_inputs import LIFECYCLE_RULES
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        bad = dict(LIFECYCLE_RULES["Rules"][0], Filter={
            "Prefix": "fixture/",
            "Tag": {"Key": "fixture", "Value": "invalid-combination"},
        })
        ctx.call("put_bucket_lifecycle_configuration",
                 dict(target, LifecycleConfiguration={"Rules": [bad]}),
                 400, "InvalidRequest", "Filter must have exactly one of Prefix, Tag, or And specified")
        ctx.call("get_bucket_lifecycle_configuration", target, 404, "NoSuchLifecycleConfiguration")


tc193_malformed_filter.tc_id = "TC193"

def tc194_invalid_expiry_value(ctx):
    """Invalid expiry value."""
    from .standard_inputs import LIFECYCLE_RULES
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        invalid = dict(LIFECYCLE_RULES["Rules"][0], Expiration={"Days": -1})
        ctx.call("put_bucket_lifecycle_configuration",
                 dict(target, LifecycleConfiguration={"Rules": [invalid]}),
                 400, "InvalidRequest", "Days must be positive integer when used with Expiration")
        ctx.call("get_bucket_lifecycle_configuration", target, 404, "NoSuchLifecycleConfiguration")


tc194_invalid_expiry_value.tc_id = "TC194"

def tc195_lifecycle_permission_denied(ctx):
    """Lifecycle permission denied."""
    from .standard_inputs import LIFECYCLE_RULES
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket:
        with use():
            ctx.call("put_bucket_lifecycle_configuration",{"Bucket":bucket,"LifecycleConfiguration":LIFECYCLE_RULES},403,"AccessDenied")

tc195_lifecycle_permission_denied.tc_id = "TC195"

def tc196_overlapping_rules(ctx):
    """Overlapping rules."""
    from .standard_inputs import LIFECYCLE_RULES
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        a=LIFECYCLE_RULES["Rules"][0]
        b=dict(a,ID="specific-fixture-subprefix",Filter={"Prefix":"lifecycle-fixture/sub/"},Expiration={"Days":2})
        ctx.call("put_bucket_lifecycle_configuration",dict(target,LifecycleConfiguration={"Rules":[a,b]}))
        try:
            config=ctx.call("get_bucket_lifecycle_configuration",target)
            ctx.equal({rule["ID"]:rule["Expiration"]["Days"] for rule in config["Rules"]},
                      {a["ID"]:1,b["ID"]:2},"Overlapping lifecycle rules round trip")
        finally:
            ctx.call("delete_bucket_lifecycle",target,204)

tc196_overlapping_rules.tc_id = "TC196"

def tc243_invalid_update_preserves_lifecycle(ctx):
    """Invalid update preserves lifecycle."""
    from .standard_inputs import LIFECYCLE_RULES
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        ctx.call("put_bucket_lifecycle_configuration",dict(target,LifecycleConfiguration=LIFECYCLE_RULES))
        before=ctx.call("get_bucket_lifecycle_configuration",target)["Rules"]
        try:
            rule=dict(LIFECYCLE_RULES["Rules"][0],Status="Invalid")
            ctx.call("put_bucket_lifecycle_configuration",
                     dict(target, LifecycleConfiguration={"Rules": [rule]}),
                     400, "InvalidRequest", "Status must be set to either Enabled or Disabled")
            ctx.equal(ctx.call("get_bucket_lifecycle_configuration",target)["Rules"],before,"Invalid lifecycle update changed rule")
        finally:
            ctx.call("delete_bucket_lifecycle",target,204)

tc243_invalid_update_preserves_lifecycle.tc_id = "TC243"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc190_save_and_read_rules,
    tc191_edit_disable_delete_rule,
    tc193_malformed_filter,
    tc194_invalid_expiry_value,
    tc195_lifecycle_permission_denied,
    tc196_overlapping_rules,
    tc243_invalid_update_preserves_lifecycle,
]
