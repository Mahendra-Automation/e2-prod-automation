
def tc253_create_from_buckets_by_region(ctx):
    """Create from Buckets by region."""
    ctx.workflow()

tc253_create_from_buckets_by_region.tc_id = "TC253"

def tc254_create_from_dashboard(ctx):
    """Create from Dashboard."""
    ctx.workflow()

tc254_create_from_dashboard.tc_id = "TC254"

def tc255_unversioned_duplicate_upload(ctx):
    """Unversioned duplicate upload."""
    ctx.workflow()

tc255_unversioned_duplicate_upload.tc_id = "TC255"

def tc256_versioned_duplicate_upload(ctx):
    """Versioned duplicate upload."""
    ctx.workflow()

tc256_versioned_duplicate_upload.tc_id = "TC256"

def tc257_lock_without_default_retention(ctx):
    """Lock without default retention."""
    ctx.workflow()

tc257_lock_without_default_retention.tc_id = "TC257"

def tc258_encryption_during_creation(ctx):
    """Encryption during creation."""
    ctx.workflow()

tc258_encryption_during_creation.tc_id = "TC258"

def tc259_quick_setup_copy_settings(ctx):
    """Quick setup copy settings."""
    ctx.workflow()

tc259_quick_setup_copy_settings.tc_id = "TC259"

def tc260_quick_setup_override(ctx):
    """Quick setup override."""
    ctx.workflow()

tc260_quick_setup_override.tc_id = "TC260"

def tc261_duplicate_bucket_same_region(ctx):
    """Duplicate bucket same region."""
    ctx.workflow()

tc261_duplicate_bucket_same_region.tc_id = "TC261"

def tc262_duplicate_name_across_regions(ctx):
    """Duplicate name across regions."""
    ctx.workflow()

tc262_duplicate_name_across_regions.tc_id = "TC262"

def tc263_invalid_creation_inputs(ctx):
    """Invalid creation inputs."""
    ctx.workflow()

tc263_invalid_creation_inputs.tc_id = "TC263"

def tc264_cancel_creation(ctx):
    """Cancel creation."""
    ctx.workflow()

tc264_cancel_creation.tc_id = "TC264"

def tc269_delete_empty_bucket(ctx):
    """Delete empty bucket."""
    ctx.workflow()

tc269_delete_empty_bucket.tc_id = "TC269"

def tc270_reject_nonempty_deletion(ctx):
    """Reject nonempty deletion."""
    ctx.workflow()

tc270_reject_nonempty_deletion.tc_id = "TC270"

def tc271_reject_bucket_with_hidden_versions(ctx):
    """Reject bucket with hidden versions."""
    ctx.workflow()

tc271_reject_bucket_with_hidden_versions.tc_id = "TC271"

def tc272_delete_versions_then_bucket(ctx):
    """Delete versions then bucket."""
    ctx.workflow()

tc272_delete_versions_then_bucket.tc_id = "TC272"

def tc273_cancel_deletion(ctx):
    """Cancel deletion."""
    ctx.workflow()

tc273_cancel_deletion.tc_id = "TC273"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc253_create_from_buckets_by_region,
    tc254_create_from_dashboard,
    tc255_unversioned_duplicate_upload,
    tc256_versioned_duplicate_upload,
    tc257_lock_without_default_retention,
    tc258_encryption_during_creation,
    tc259_quick_setup_copy_settings,
    tc260_quick_setup_override,
    tc261_duplicate_bucket_same_region,
    tc262_duplicate_name_across_regions,
    tc263_invalid_creation_inputs,
    tc264_cancel_creation,
    tc269_delete_empty_bucket,
    tc270_reject_nonempty_deletion,
    tc271_reject_bucket_with_hidden_versions,
    tc272_delete_versions_then_bucket,
    tc273_cancel_deletion,
]
