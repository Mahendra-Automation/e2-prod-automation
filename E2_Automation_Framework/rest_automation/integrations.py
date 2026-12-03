def tc211_invalid_destination(ctx):
    """Invalid destination."""
    from .event_fixtures import notify_config
    with ctx.bucket() as bucket:
        config = notify_config("invalid-queue-arn")
        ctx.call("put_bucket_notification_configuration", {"Bucket": bucket, "NotificationConfiguration": config},
                 400, "InvalidArgument")
        saved = ctx.call("get_bucket_notification_configuration", {"Bucket": bucket})
        ctx.equal(saved.get("QueueConfigurations", []), [], "No invalid destination persisted")

tc211_invalid_destination.tc_id = "TC211"

def tc213_inaccessible_log_target(ctx):
    """Inaccessible log target."""
    from .bucket_names import new_bucket_name
    with ctx.bucket() as bucket:
        target = {"Bucket": bucket}
        missing = new_bucket_name(ctx.config["region_codes"][ctx.region])
        config = {"LoggingEnabled": {"TargetBucket": missing, "TargetPrefix": "audit-test/"}}
        ctx.call("put_bucket_logging", dict(target, BucketLoggingStatus=config),
                 404, "NoSuchBucket", "The specified bucket does not exist")
        logging = ctx.call("get_bucket_logging", target)
        ctx.equal(logging.get("LoggingEnabled"), None,
                  "Source bucket logging after rejected update")


tc213_inaccessible_log_target.tc_id = "TC213"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc211_invalid_destination,
    tc213_inaccessible_log_target,
]
