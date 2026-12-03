from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc172_save_and_read_rules(ctx):
    """Save and read rules."""
    from .standard_inputs import CORS_RULES
    settings = ctx.inputs.get("settings", CORS_RULES)
    expected = [{"MaxAgeSeconds": 0, **rule} for rule in settings["CORSRules"]]
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        ctx.call("put_bucket_cors", dict(target, CORSConfiguration=settings))
        try:
            saved = ctx.call("get_bucket_cors", target)["CORSRules"]
            observed = [{"MaxAgeSeconds": 0, **rule} for rule in saved]
            ctx.equal(observed, expected, "Saved CORS rules")
        finally:
            ctx.call("delete_bucket_cors", target, 200)
        remaining = ctx.call("get_bucket_cors", target).get("CORSRules", [])
        ctx.equal(remaining, [], "CORS rules after deletion")


tc172_save_and_read_rules.tc_id = "TC172"

def tc173_allowed_preflight(ctx):
    """Allowed preflight."""
    from .standard_inputs import CORS_ORIGIN, CORS_RULES, cors_preflight
    with ctx.bucket() as bucket:
        ctx.call("put_bucket_cors",{"Bucket":bucket,"CORSConfiguration":CORS_RULES})
        headers = cors_preflight(
            ctx, bucket, CORS_ORIGIN, status=204,
            response_headers={"access-control-allow-origin": CORS_ORIGIN},
        )
        methods = {method.strip() for method in headers.get("access-control-allow-methods", "").split(",")
                   if method.strip()}
        ctx.equal("GET" in methods, True, f"Allowed methods include GET ({sorted(methods)})")
        # E2 issue: preflight advertises methods outside the bucket's GET-only rule.
        extra_methods = methods - {"GET"}
        logger = getattr(ctx, "logger", None)
        if extra_methods and logger:
            logger.warning("%s | region=%s bucket=%s | E2 CORS issue: unexpected allowed methods %s",
                           ctx.case_id, ctx.region, bucket, ", ".join(sorted(extra_methods)))

tc173_allowed_preflight.tc_id = "TC173"

def tc174_delete_cors(ctx):
    """Delete CORS."""
    from .standard_inputs import CORS_RULES
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        ctx.call("put_bucket_cors",dict(target,CORSConfiguration=CORS_RULES))
        ctx.call("delete_bucket_cors", target, 200)
        remaining = ctx.call("get_bucket_cors", target, 200).get("CORSRules", [])
        ctx.equal(remaining, [], "CORS rules after deletion")

tc174_delete_cors.tc_id = "TC174"

def tc175_invalid_cors_rule(ctx):
    """Invalid CORS rule."""
    from .standard_inputs import CORS_ORIGIN
    with ctx.bucket() as bucket:
        rules={"CORSRules":[{"AllowedOrigins":[CORS_ORIGIN],"AllowedMethods":["TRACE"]}]}
        ctx.call("put_bucket_cors",{"Bucket":bucket,"CORSConfiguration":rules},400,"InvalidRequest")

tc175_invalid_cors_rule.tc_id = "TC175"

def tc176_disallowed_origin(ctx):
    """Disallowed origin."""
    from .standard_inputs import CORS_RULES, cors_preflight
    with ctx.bucket() as bucket:
        ctx.call("put_bucket_cors",{"Bucket":bucket,"CORSConfiguration":CORS_RULES})
        cors_preflight(ctx,bucket,"https://unlisted.example",status=403)

tc176_disallowed_origin.tc_id = "TC176"

def tc177_cors_permission_denied(ctx):
    """CORS permission denied."""
    from .standard_inputs import CORS_RULES
    with ctx.restricted_client("read_only") as use, ctx.bucket() as bucket:
        with use():
            ctx.call("put_bucket_cors",{"Bucket":bucket,"CORSConfiguration":CORS_RULES},403,"AccessDenied")

tc177_cors_permission_denied.tc_id = "TC177"

def tc178_overlapping_rules(ctx):
    """Overlapping rules."""
    from .standard_inputs import CORS_ORIGIN, cors_preflight
    with ctx.bucket() as bucket:
        rules={"CORSRules":[
            {"AllowedOrigins":[CORS_ORIGIN],"AllowedMethods":["GET"],"MaxAgeSeconds":30},
            {"AllowedOrigins":[CORS_ORIGIN],"AllowedMethods":["GET"],"MaxAgeSeconds":60},
        ]}
        ctx.call("put_bucket_cors",{"Bucket":bucket,"CORSConfiguration":rules})
        cors_preflight(ctx,bucket,CORS_ORIGIN,response_headers={"access-control-max-age":"30"})

tc178_overlapping_rules.tc_id = "TC178"

def tc179_wildcard_versus_exact_origins(ctx):
    """Wildcard versus exact origins."""
    from .standard_inputs import CORS_ORIGIN, CORS_RULES, cors_preflight
    with ctx.bucket() as bucket:
        params={"Bucket":bucket}
        other="https://other.example"
        ctx.call("put_bucket_cors",dict(params,CORSConfiguration=CORS_RULES))
        cors_preflight(ctx,bucket,CORS_ORIGIN,response_headers={"access-control-allow-origin":CORS_ORIGIN})
        cors_preflight(ctx,bucket,other,status=403)
        wildcard={"CORSRules":[{"AllowedOrigins":["*"],"AllowedMethods":["GET"]}]}
        ctx.call("put_bucket_cors",dict(params,CORSConfiguration=wildcard))
        cors_preflight(ctx,bucket,other,response_headers={"access-control-allow-origin":"*"})

tc179_wildcard_versus_exact_origins.tc_id = "TC179"

def tc180_rule_limits_and_repeat_deletion(ctx):
    """Rule limits and repeat deletion."""
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        rules=[{"ID":f"rule-{i}","AllowedOrigins":[f"https://site-{i}.example"],"AllowedMethods":["GET"]} for i in range(100)]
        ctx.call("put_bucket_cors",dict(target,CORSConfiguration={"CORSRules":rules}))
        ctx.equal(len(ctx.call("get_bucket_cors",target)["CORSRules"]),100,"Maximum CORS rule count")
        ctx.call("delete_bucket_cors", target, 200)
        ctx.call("delete_bucket_cors", target, 200)
        remaining = ctx.call("get_bucket_cors", target, 200).get("CORSRules", [])
        ctx.equal(remaining, [], "CORS rules after repeated deletion")

tc180_rule_limits_and_repeat_deletion.tc_id = "TC180"

def tc240_replace_origin_and_verify(ctx):
    """Replace origin and verify."""
    from .standard_inputs import CORS_ORIGIN, CORS_RULES, cors_preflight
    with ctx.bucket() as bucket:
        target={"Bucket":bucket}
        ctx.call("put_bucket_cors",dict(target,CORSConfiguration=CORS_RULES))
        replacement="https://replacement.example"
        rules={"CORSRules":[{"AllowedOrigins":[replacement],"AllowedMethods":["GET"]}]}
        ctx.call("put_bucket_cors",dict(target,CORSConfiguration=rules))
        cors_preflight(ctx,bucket,replacement,response_headers={"access-control-allow-origin":replacement})
        cors_preflight(ctx,bucket,CORS_ORIGIN,status=403)

tc240_replace_origin_and_verify.tc_id = "TC240"

def tc241_invalid_update_preserves_cors(ctx):
    """Invalid update preserves CORS."""
    from .standard_inputs import CORS_ORIGIN, CORS_RULES, cors_preflight
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        ctx.call("put_bucket_cors", dict(target, CORSConfiguration=CORS_RULES))
        before = ctx.call("get_bucket_cors", target)["CORSRules"]
        expected = [{"MaxAgeSeconds": 0, **rule} for rule in CORS_RULES["CORSRules"]]
        ctx.equal([{"MaxAgeSeconds": 0, **rule} for rule in before], expected, "Original GET rule")
        invalid = {"CORSRules": [{"AllowedOrigins": [CORS_ORIGIN], "AllowedMethods": ["TRACE"]}]}
        ctx.call("put_bucket_cors", dict(target, CORSConfiguration=invalid), 400, "InvalidRequest")
        after = ctx.call("get_bucket_cors", target)["CORSRules"]
        ctx.equal(after, before, "Original GET rule after rejected TRACE update")
        cors_preflight(ctx, bucket, CORS_ORIGIN, status=204,
                       response_headers={"access-control-allow-origin": CORS_ORIGIN})


tc241_invalid_update_preserves_cors.tc_id = "TC241"

def tc252_delete_cors_preserve_tags(ctx):
    """Delete CORS preserve tags."""
    from .standard_inputs import OBJECT_TAGS, CORS_RULES
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        tags = {"TagSet": ctx.inputs.get("tags", OBJECT_TAGS["TagSet"])}
        ctx.call("put_bucket_tagging", dict(target, Tagging=tags), 200)
        ctx.call("put_bucket_cors", dict(target, CORSConfiguration=ctx.inputs.get("cors", CORS_RULES)))
        ctx.call("delete_bucket_cors", target, 200)
        remaining = ctx.call("get_bucket_cors", target, 200).get("CORSRules", [])
        ctx.equal(remaining, [], "CORS rules after deletion")
        ctx.equal(ctx.call("get_bucket_tagging", target)["TagSet"], tags["TagSet"],
                  "Bucket tags after deleting CORS")


tc252_delete_cors_preserve_tags.tc_id = "TC252"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc172_save_and_read_rules,
    tc173_allowed_preflight,
    tc174_delete_cors,
    tc175_invalid_cors_rule,
    tc176_disallowed_origin,
    tc177_cors_permission_denied,
    tc178_overlapping_rules,
    tc179_wildcard_versus_exact_origins,
    tc180_rule_limits_and_repeat_deletion,
    tc240_replace_origin_and_verify,
    tc241_invalid_update_preserves_cors,
    tc252_delete_cors_preserve_tags,
]
