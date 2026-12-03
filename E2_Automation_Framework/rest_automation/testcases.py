from . import authentication, permissions, buckets, objects, object_keys, conditional_writes, ranges, copy, deletion, listing, object_tags, multipart, versioning, object_lock, retention, cors, encryption, lifecycle, policy_tags, integrations, select_content

# main.py selects modules here. Each module owns its editable CASES list.
CASES = {
    "authentication": authentication.CASES,
    "permissions": permissions.CASES,
    "buckets": buckets.CASES,
    "objects": objects.CASES,
    "object_keys": object_keys.CASES,
    "conditional_writes": conditional_writes.CASES,
    "ranges": ranges.CASES,
    "copy": copy.CASES,
    "deletion": deletion.CASES,
    "listing": listing.CASES,
    "object_tags": object_tags.CASES,
    "multipart": multipart.CASES,
    "versioning": versioning.CASES,
    "object_lock": object_lock.CASES,
    "retention": retention.CASES,
    "cors": cors.CASES,
    "encryption": encryption.CASES,
    "lifecycle": lifecycle.CASES,
    "policy_tags": policy_tags.CASES,
    "integrations": integrations.CASES,
    "select_content": select_content.CASES,
}
