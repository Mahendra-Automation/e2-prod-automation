
def tc288_apply_bucket_cors(ctx):
    """Apply bucket CORS."""
    ctx.workflow()

tc288_apply_bucket_cors.tc_id = "TC288"

def tc289_disallowed_method_or_header(ctx):
    """Disallowed method or header."""
    ctx.workflow()

tc289_disallowed_method_or_header.tc_id = "TC289"

def tc290_regional_bucket_cors_isolation(ctx):
    """Regional bucket CORS isolation."""
    ctx.workflow()

tc290_regional_bucket_cors_isolation.tc_id = "TC290"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc288_apply_bucket_cors,
    tc289_disallowed_method_or_header,
    tc290_regional_bucket_cors_isolation,
]
