import hashlib
import json
import pytest
from pathlib import Path
from uuid import uuid4
from rest_automation.config import load_config, populated_regions, ROOT
from rest_automation.s3_client import client_for, bucket_name, ensure_bucket

def test_upload_download_compare_and_remove_user_files():
    manifest = ROOT / 'test_data' / 'uploads' / 'upload_manifest.json'
    files = json.loads(manifest.read_text(encoding='utf-8')).get('files', [])
    if not files:
        pytest.skip('Add real files to test_data/uploads and list them in upload_manifest.json')
    config = load_config()
    regions = populated_regions(config)
    if not regions:
        pytest.skip('Add keys for an enabled region in config/region_credentials.json')
    failures = []
    upload_root = (ROOT / 'test_data' / 'uploads').resolve()
    for region in regions:
        try:
            client = client_for(region)
            bucket = ensure_bucket(client, bucket_name(region, config))
            for item in files:
                source = (upload_root / item['path']).resolve()
                if not source.is_relative_to(upload_root):
                    failures.append(f'{region}: path must remain under test_data/uploads: {item["path"]}')
                    continue
                if not source.is_file():
                    failures.append(f'{region}: missing upload file {item["path"]}')
                    continue
                payload = source.read_bytes()
                digest = hashlib.sha256(payload).hexdigest()
                if item.get('sha256') and item['sha256'].lower() != digest:
                    failures.append(f'{region}: input checksum mismatch for {item["path"]}')
                    continue
                key = f"automation-test/{uuid4().hex}/{source.name}"
                uploaded = False
                try:
                    client.upload_file(str(source), bucket, key)
                    uploaded = True
                    body = client.get_object(Bucket=bucket, Key=key)['Body'].read()
                    assert body == payload, f'{region}: downloaded bytes differ for {item["path"]}'
                except Exception as exc:
                    failures.append(f'{region} {item["path"]}: {exc}')
                finally:
                    if uploaded:
                        try:
                            client.delete_object(Bucket=bucket, Key=key)
                        except Exception as exc:
                            failures.append(f'{region} {item["path"]}: cleanup failed: {exc}')
        except Exception as exc:
            failures.append(f'{region}: {exc}')
    assert not failures, '\n'.join(failures)
