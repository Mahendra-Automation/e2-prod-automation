
def tc274_governance_default_at_creation(ctx):
    """Governance default at creation."""
    ctx.workflow()

tc274_governance_default_at_creation.tc_id = "TC274"

def tc275_compliance_default_at_creation(ctx):
    """Compliance default at creation."""
    ctx.workflow()

tc275_compliance_default_at_creation.tc_id = "TC275"

def tc276_deny_governance_deletion(ctx):
    """Deny governance deletion."""
    ctx.workflow()

tc276_deny_governance_deletion.tc_id = "TC276"

def tc277_explicit_governance_bypass(ctx):
    """Explicit governance bypass."""
    ctx.workflow()

tc277_explicit_governance_bypass.tc_id = "TC277"

def tc278_deny_compliance_bypass(ctx):
    """Deny compliance bypass."""
    ctx.workflow()

tc278_deny_compliance_bypass.tc_id = "TC278"

def tc279_overwrite_retains_earlier_version(ctx):
    """Overwrite retains earlier version."""
    ctx.workflow()

tc279_overwrite_retains_earlier_version.tc_id = "TC279"

def tc280_change_default_duration(ctx):
    """Change default duration."""
    ctx.workflow()

tc280_change_default_duration.tc_id = "TC280"

def tc281_hold_survives_expiry(ctx):
    """Hold survives expiry."""
    ctx.workflow()

tc281_hold_survives_expiry.tc_id = "TC281"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc274_governance_default_at_creation,
    tc275_compliance_default_at_creation,
    tc276_deny_governance_deletion,
    tc277_explicit_governance_bypass,
    tc278_deny_compliance_bypass,
    tc279_overwrite_retains_earlier_version,
    tc280_change_default_duration,
    tc281_hold_survives_expiry,
]
