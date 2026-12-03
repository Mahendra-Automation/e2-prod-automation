import pytest
from rest_automation.config import load_config, populated_regions
from rest_automation.s3_client import client_for

def test_credentials_authenticate_in_each_populated_region():
    config = load_config()
    regions = populated_regions(config)
    if not regions:
        pytest.skip('Add accesskey and secret key for enabled regions in config/region_credentials.json')
    failures = []
    for region in regions:
        try:
            response = client_for(region).list_buckets()
            assert response.get('ResponseMetadata', {}).get('HTTPStatusCode') == 200
        except Exception as exc:
            failures.append(f'{region}: {exc}')
    assert not failures, '\n'.join(failures)
