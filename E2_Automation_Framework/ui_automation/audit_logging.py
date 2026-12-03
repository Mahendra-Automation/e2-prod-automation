
def tc295_enable_audit_during_creation(ctx):
    """Enable audit during creation."""
    ctx.workflow()

tc295_enable_audit_during_creation.tc_id = "TC295"

def tc296_edit_logging_prefix(ctx):
    """Edit logging prefix."""
    ctx.workflow()

tc296_edit_logging_prefix.tc_id = "TC296"

def tc297_reject_cross_region_target(ctx):
    """Reject cross region target."""
    ctx.workflow()

tc297_reject_cross_region_target.tc_id = "TC297"

def tc298_hourly_log_delivery(ctx):
    """Hourly log delivery."""
    ctx.workflow()

tc298_hourly_log_delivery.tc_id = "TC298"

def tc299_entry_threshold_delivery(ctx):
    """Entry threshold delivery."""
    ctx.workflow()

tc299_entry_threshold_delivery.tc_id = "TC299"

def tc300_disable_and_distinguish_buffered_events(ctx):
    """Disable and distinguish buffered events."""
    ctx.workflow()

tc300_disable_and_distinguish_buffered_events.tc_id = "TC300"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc295_enable_audit_during_creation,
    tc296_edit_logging_prefix,
    tc297_reject_cross_region_target,
    tc298_hourly_log_delivery,
    tc299_entry_threshold_delivery,
    tc300_disable_and_distinguish_buffered_events,
]
