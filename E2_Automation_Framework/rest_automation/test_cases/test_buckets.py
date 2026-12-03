import pytest
from rest_automation.config import load_config, populated_regions
from rest_automation.s3_client import client_for, bucket_name, ensure_bucket

def test_date_stamped_bucket_per_configured_region():
    config = load_config()
    regions = populated_regions(config)
    if not regions:
        pytest.skip('Add accesskey and secret key for at least one enabled region in config/region_credentials.json')
    failures = []
    for region in regions:
        try:
            client = client_for(region)
            bucket = ensure_bucket(client, bucket_name(region, config))
            client.head_bucket(Bucket=bucket)
            print(f'PASS {region}: {bucket}')
        except Exception as exc:
            failures.append(f'{region}: {exc}')
    assert not failures, '\n'.join(failures)
