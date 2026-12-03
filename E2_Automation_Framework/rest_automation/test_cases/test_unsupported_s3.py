import pytest
from botocore.exceptions import ClientError
from rest_automation.config import load_config, populated_regions
from rest_automation.s3_client import client_for, bucket_name, ensure_bucket

@pytest.mark.parametrize('operation', [
    'put_bucket_acl', 'put_object_acl', 'get_bucket_analytics_configuration',
    'get_bucket_metrics_configuration', 'get_bucket_request_payment',
])
def test_faq_unsupported_bucket_api_operations(operation):
    config = load_config()
    regions = populated_regions(config)
    if not regions:
        pytest.skip('Add credentials for an enabled region before API compatibility checks')
    client = client_for(regions[0])
    bucket = ensure_bucket(client, bucket_name(regions[0], config))
    call = getattr(client, operation)
    if operation == 'put_object_acl':
        from uuid import uuid4
        key = 'automation-unsupported-acl/' + uuid4().hex
        client.put_object(Bucket=bucket, Key=key, Body=b'')
        try:
            with pytest.raises(ClientError):
                call(Bucket=bucket, Key=key, ACL='private')
        finally:
            client.delete_object(Bucket=bucket, Key=key)
    else:
        with pytest.raises(ClientError):
            if operation == 'put_bucket_acl':
                call(Bucket=bucket, ACL='private')
            elif operation in ('get_bucket_analytics_configuration', 'get_bucket_metrics_configuration'):
                call(Bucket=bucket, Id='faq-unsupported-check')
            else:
                call(Bucket=bucket)
