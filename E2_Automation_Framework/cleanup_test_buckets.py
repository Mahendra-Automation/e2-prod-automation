"""Find and remove disposable buckets created by the E2 REST suites."""

import argparse
from collections import defaultdict
from contextlib import closing
from datetime import datetime
import json
import re
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

from rest_automation.config import ROOT, load_config, populated_regions
from rest_automation.s3_client import client_for
from run_logging import run_logger, safe_message


BUCKET_CHARS = re.compile(r"[A-Za-z0-9._-]{1,255}")
CREATED_BUCKET = re.compile(
    r"\brest_automation\.\S+ TC\d+ region=(?P<region>.+?) "
    r"bucket=['\"]?(?P<name>[A-Za-z0-9._-]+)['\"]?(?: \|)? CreateBucket \| "
    r".*?\bresponse code=2\d\d\b"
)
KNOWN_PREFIXES = ("xn--", "sthree-", "amzn-s3-demo-")
KNOWN_SUFFIXES = ("-s3alias", "--ol-s3", ".mrap", "--x-s3", "--table-s3", "-an")


def read_trace_buckets(path, endpoints, logged, logger):
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                run = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping invalid trace row %s:%s", path.name, line_number)
                continue
            if not isinstance(run, dict) or not isinstance(run.get("requests"), list):
                continue
            region = run.get("region")
            if region not in endpoints:
                continue
            endpoint = urlsplit(endpoints[region])
            pending_bucket = None
            for event in run["requests"]:
                if not isinstance(event, dict):
                    pending_bucket = None
                    continue
                if "method" in event:
                    pending_bucket = None
                    url = urlsplit(event.get("url", ""))
                    name = unquote(url.path.removeprefix("/"))
                    if (
                        event["method"] == "PUT"
                        and (url.scheme, url.netloc) == (endpoint.scheme, endpoint.netloc)
                        and BUCKET_CHARS.fullmatch(name)
                        and event.get("bucket", name) == name
                    ):
                        pending_bucket = name
                elif "operation" in event:
                    if (
                        pending_bucket
                        and event["operation"] == "CreateBucket"
                        and event.get("status") in (200, 201, 204)
                    ):
                        logged[region].add(pending_bucket)
                    pending_bucket = None


def recorded_buckets(config, logger):
    logged = defaultdict(set)
    for path in sorted((ROOT / "logs").rglob("*.log")):
        if path.name.startswith("cleanup-"):
            continue
        try:
            with path.open(encoding="utf-8-sig", errors="replace") as stream:
                for line in stream:
                    match = CREATED_BUCKET.search(line)
                    if match and match["region"] in config["endpoints"]:
                        logged[match["region"]].add(match["name"])
        except OSError as exc:
            logger.warning("Could not read %s (%s)", path.name, type(exc).__name__)
    for path in sorted((ROOT / "reports/rest").glob("*.jsonl")):
        try:
            read_trace_buckets(path, config["endpoints"], logged, logger)
        except OSError as exc:
            logger.warning("Could not read %s (%s)", path.name, type(exc).__name__)
    return logged


def assigned_buckets(data):
    names = set()
    if isinstance(data, dict):
        if isinstance(data.get("assigned_bucket"), str):
            names.add(data["assigned_bucket"].casefold())
        for value in data.values():
            names.update(assigned_buckets(value))
    elif isinstance(data, list):
        for value in data:
            names.update(assigned_buckets(value))
    return names


def generated_bucket_pattern(config, region):
    code = config["region_codes"][region]
    stems = {
        re.sub(r"[^a-z0-9-]+", "-", f"{prefix}-{code}".lower())[:37].strip("-") or "e2"
        for prefix in ("e2", config["bucket_prefix"])
    }
    cores = "|".join(map(re.escape, sorted(stems)))
    prefixes = "|".join(map(re.escape, KNOWN_PREFIXES))
    suffixes = "|".join(map(re.escape, KNOWN_SUFFIXES))
    timestamp = r"(?P<stamp>\d{14})-[0-9a-f]{10}"
    return re.compile(
        rf"(?P<prefix>{prefixes})?(?:{cores})-{timestamp}(?P<suffix>{suffixes})?"
    )


def matches_generated_name(pattern, bucket):
    match = pattern.fullmatch(bucket)
    if not match or (match["prefix"] and match["suffix"]):
        return False
    try:
        datetime.strptime(match["stamp"], "%Y%m%d%H%M%S")
    except ValueError:
        return False
    return True


def page_items(client, operation, field, **params):
    for page in client.get_paginator(operation).paginate(**params):
        yield from page.get(field, ())


def version_targets(client, target):
    status = client.get_bucket_versioning(**target).get("Status")
    if status is None:
        return
    if status not in ("Enabled", "Suspended"):
        raise ValueError(f"Unexpected bucket versioning status {status!r}")
    for page in client.get_paginator("list_object_versions").paginate(**target):
        for kind in ("Versions", "DeleteMarkers"):
            for item in page.get(kind, ()):
                yield {"Key": item["Key"], "VersionId": item["VersionId"]}


def delete_bucket_contents(client, bucket, expected_region):
    target = {"Bucket": bucket}
    actual_region = client.get_bucket_location(**target).get("LocationConstraint") or "us-east-1"
    if actual_region != expected_region:
        raise ValueError(f"Bucket belongs to {actual_region}, expected {expected_region}")

    uploads = list(page_items(client, "list_multipart_uploads", "Uploads", **target))
    versions = list(version_targets(client, target))
    # Snapshot each listing before deleting so removing an item cannot move its continuation marker.
    for upload in uploads:
        client.abort_multipart_upload(**target, Key=upload["Key"], UploadId=upload["UploadId"])
    for version in versions:
        client.delete_object(**target, **version)

    objects = list(page_items(client, "list_objects_v2", "Contents", **target))
    for item in objects:
        client.delete_object(**target, Key=item["Key"])

    if (
        next(version_targets(client, target), None) is not None
        or next(page_items(client, "list_objects_v2", "Contents", **target), None) is not None
        or next(page_items(client, "list_multipart_uploads", "Uploads", **target), None) is not None
    ):
        raise ValueError("Bucket is no longer empty or still has unfinished uploads")
    client.delete_bucket(**target)
    return len(objects), len(versions), len(uploads)


def error_message(exc, secrets):
    if isinstance(exc, ClientError):
        code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", "-")
        detail = exc.response.get("Error", {})
        message = f"{exc.operation_name}: HTTP {code} {detail.get('Code', '')} {detail.get('Message', '')}"
    else:
        message = str(exc)
    return safe_message(message, secrets)


def clean_region(config, region, logged, protected, args, logger):
    pattern = generated_bucket_pattern(config, region)
    secrets = tuple(config["credentials"][region].get(key) for key in ("accesskey", "secret key"))
    failures = 0
    with closing(client_for(region, config=config)) as client:
        try:
            names = sorted({item["Name"] for item in page_items(client, "list_buckets", "Buckets")})
        except (ClientError, BotoCoreError) as exc:
            logger.error("%s | listing failed | %s", region, error_message(exc, secrets))
            return 1
        for name in names:
            if name.casefold() in protected:
                continue
            if name in logged:
                source = "recorded suite CreateBucket"
            elif matches_generated_name(pattern, name):
                if not args.include_unlogged_generated:
                    logger.info("%s | %s | SKIP | matches suite naming, no creation record", region, name)
                    continue
                source = "suite naming match, no creation record"
            else:
                continue
            if not args.delete:
                logger.info("%s | %s | WOULD DELETE | %s", region, name, source)
                continue
            logger.info("%s | %s | deleting | %s", region, name, source)
            try:
                objects, versions, uploads = delete_bucket_contents(client, name, config["region_codes"][region])
            except (ClientError, BotoCoreError, ValueError) as exc:
                failures += 1
                logger.error("%s | %s | cleanup failed | %s", region, name, error_message(exc, secrets))
            else:
                logger.info(
                    "%s | %s | DELETED | objects=%d versions_and_markers=%d aborted_uploads=%d",
                    region, name, objects, versions, uploads,
                )
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", action="append", help="Regional display name. Repeat to select several.")
    parser.add_argument("--delete", action="store_true", help="Delete candidates. The default only previews.")
    parser.add_argument(
        "--include-unlogged-generated", action="store_true",
        help="Also include names matching the suite's exact regional naming pattern without a local creation record.",
    )
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    config = load_config()
    available = populated_regions(config)
    if not available:
        parser.error("No regions have credentials.")
    regions = available
    if args.region:
        by_name = {region.casefold(): region for region in available}
        for selected in args.region:
            if selected.casefold() not in by_name:
                parser.error(f"Unknown region or missing credentials: {selected}")
        regions = list(dict.fromkeys(by_name[selected.casefold()] for selected in args.region))

    protected = assigned_buckets(config["case_environment"])
    rest_inputs = ROOT / "testdata/rest_cases.json"
    if rest_inputs.is_file():
        protected.update(assigned_buckets(json.loads(rest_inputs.read_text(encoding="utf-8-sig"))))

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8]
    log_path = ROOT / "logs" / f"cleanup-{run_id}.log"
    with run_logger(log_path) as logger:
        logger.info("Cleanup log %s | mode=%s", log_path, "delete" if args.delete else "preview")
        if not args.region:
            for region in config["endpoints"]:
                if region not in available:
                    logger.warning("%s | skipped | credentials missing", region)
        logged = recorded_buckets(config, logger)
        failures = sum(
            clean_region(config, region, logged[region], protected, args, logger) for region in regions
        )
        logger.info("Cleanup finished | region and bucket failures=%d", failures)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
