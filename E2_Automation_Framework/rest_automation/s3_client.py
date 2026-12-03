import boto3
from botocore.config import Config
from .config import load_config
from .bucket_names import new_bucket_name

def client_for(region, credentials=None, config=None):
    config = config or load_config()
    creds = credentials or config['credentials'][region]
    return boto3.client('s3', endpoint_url=config['endpoints'][region],
        region_name=config['region_codes'][region], aws_access_key_id=creds['accesskey'],
        aws_secret_access_key=creds['secret key'],
        config=Config(signature_version='s3v4', request_checksum_calculation='when_required', s3={'addressing_style': 'path'}, retries={'max_attempts': 2}))

def bucket_name(region, config=None):
    config = config or load_config()
    return new_bucket_name(region, prefix=config["bucket_prefix"])

def ensure_bucket(client, bucket):
    from botocore.exceptions import ClientError
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as exc:
        code = str(exc.response.get('Error', {}).get('Code', ''))
        if code not in ('404', 'NoSuchBucket', 'NotFound'):
            raise
        client.create_bucket(Bucket=bucket)
    return bucket
