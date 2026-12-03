
def tc265_same_name_different_folders(ctx):
    """Same name different folders."""
    ctx.workflow()

tc265_same_name_different_folders.tc_id = "TC265"

def tc266_identical_versioned_uploads(ctx):
    """Identical versioned uploads."""
    ctx.workflow()

tc266_identical_versioned_uploads.tc_id = "TC266"

def tc267_enable_versioning_after_upload(ctx):
    """Enable versioning after upload."""
    ctx.workflow()

tc267_enable_versioning_after_upload.tc_id = "TC267"

def tc268_upload_after_suspension(ctx):
    """Upload after suspension."""
    ctx.workflow()

tc268_upload_after_suspension.tc_id = "TC268"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc265_same_name_different_folders,
    tc266_identical_versioned_uploads,
    tc267_enable_versioning_after_upload,
    tc268_upload_after_suspension,
]
