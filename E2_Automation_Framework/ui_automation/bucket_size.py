
def tc291_size_and_count_after_upload(ctx):
    """Size and count after upload."""
    ctx.workflow()

tc291_size_and_count_after_upload.tc_id = "TC291"

def tc292_empty_file_size_and_count(ctx):
    """Empty file size and count."""
    ctx.workflow()

tc292_empty_file_size_and_count.tc_id = "TC292"

def tc293_unversioned_overwrite_size(ctx):
    """Unversioned overwrite size."""
    ctx.workflow()

tc293_unversioned_overwrite_size.tc_id = "TC293"

def tc294_versioned_usage_accounting(ctx):
    """Versioned usage accounting."""
    ctx.workflow()

tc294_versioned_usage_accounting.tc_id = "TC294"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc291_size_and_count_after_upload,
    tc292_empty_file_size_and_count,
    tc293_unversioned_overwrite_size,
    tc294_versioned_usage_accounting,
]
