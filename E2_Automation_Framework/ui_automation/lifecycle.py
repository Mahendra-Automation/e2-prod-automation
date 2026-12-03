
def tc282_current_version_expiry(ctx):
    """Current version expiry."""
    ctx.workflow()

tc282_current_version_expiry.tc_id = "TC282"

def tc283_noncurrent_version_expiry(ctx):
    """Noncurrent version expiry."""
    ctx.workflow()

tc283_noncurrent_version_expiry.tc_id = "TC283"

def tc284_expired_marker_cleanup(ctx):
    """Expired marker cleanup."""
    ctx.workflow()

tc284_expired_marker_cleanup.tc_id = "TC284"

def tc285_invalid_rule_update(ctx):
    """Invalid rule update."""
    ctx.workflow()

tc285_invalid_rule_update.tc_id = "TC285"

def tc286_disable_and_resume(ctx):
    """Disable and resume."""
    ctx.workflow()

tc286_disable_and_resume.tc_id = "TC286"

def tc287_retention_versus_lifecycle(ctx):
    """Retention versus lifecycle."""
    ctx.workflow()

tc287_retention_versus_lifecycle.tc_id = "TC287"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc282_current_version_expiry,
    tc283_noncurrent_version_expiry,
    tc284_expired_marker_cleanup,
    tc285_invalid_rule_update,
    tc286_disable_and_resume,
    tc287_retention_versus_lifecycle,
]
