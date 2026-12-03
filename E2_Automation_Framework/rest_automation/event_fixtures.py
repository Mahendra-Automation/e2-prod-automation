"""S3 notification configuration used by the invalid-destination case."""


def notify_config(arn, prefix="", suffix=""):
    rule = {"Id": "fixture-put", "QueueArn": arn, "Events": ["s3:ObjectCreated:Put"]}
    filters = [{"Name": name, "Value": value} for name, value in (("prefix", prefix), ("suffix", suffix)) if value]
    if filters:
        rule["Filter"] = {"Key": {"FilterRules": filters}}
    return {"QueueConfigurations": [rule]}
