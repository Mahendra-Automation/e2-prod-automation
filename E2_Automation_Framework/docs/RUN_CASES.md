# Run the REST suite

Naming cases TC008, TC022, TC025, TC026, TC055–TC058, TC060–TC063, and TC098 ship with AWS S3 fixture values. The positive cases create their own buckets and objects as needed. A three-character bucket can collide with an existing name and cannot include the usual timestamp suffix. Negative naming cases use AWS's documented error codes as the compatibility expectation. An E2 difference is reported as a failure. TC023 expects E2 to accept the suite's prefix and suffix examples with HTTP 200 and verifies each bucket with HEAD. TC060 checks SDK validation locally. TC059 sends an invalid percent escape without URL normalization.

References for the naming expectations are [general-purpose bucket naming rules](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucketnamingrules.html), [object key naming](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html), and [S3 error responses](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html).

Install the dependencies with python -m pip install -r requirements.txt. Run commands from the project folder. main.py selects modules; the CASES list at the bottom of each feature file selects the individual functions. Use --list-cases for an offline preview.

    python main.py --rest --rest-modules objects,buckets --list-cases
    python main.py --rest --rest-modules objects
    python main.py --rest --rest-modules objects,buckets --email

For a first object round trip, leave only tc046_upload_and_compare_bytes uncommented in rest_automation/objects.py. It creates a regional bucket, verifies the uploaded object's response, size and bytes, then removes the test object. The bucket remains available after the case.

Generated bucket names contain a UTC timestamp (`YYYYMMDDHHMMSS`) and a unique suffix. Bucket cleanup is disabled after each test. Cases that explicitly verify bucket deletion still issue DELETE as part of the test. Comment those functions out of the buckets module's CASES list to keep every bucket during a run.

## Run across regions

The region names, endpoints, and signing codes are in `config/config.yaml`.
Supply entries under the matching region name in these local JSON files:

| File | What to enter |
|---|---|
| `config/region_credentials.json` | The region's primary `accesskey` and `secret key`. |
| `config/rest_profiles.local.json` | Separate key pairs for `read_only`, `upload_only`, `assigned_bucket`, and `governance_bypass_required` when running the cases that need them. |
| `config/rest_environment.local.json` | A real QA bucket name in `assigned_bucket` and the approved retention duration in seconds in `retention_seconds`. |

The corresponding example JSON files contain blank slots for all 20 endpoints. Blank optional inputs
block dependent cases. The governance-bypass profile is used by TC170.

    python main.py --list-regions
    python main.py
    python main.py --all-regions
    python main.py --region Singapore-2

`--list-regions` checks which primary key pairs are filled locally. With no region flag,
`main.py` runs its selected modules once per region with both primary keys present.
`--all-regions` requires all 20 primary key pairs before any cases start. The check
covers presence of credentials. The API validates credentials and permissions during the run.

## Report email

Completed runs email the results when `enabled` is true in `config/report_email.json`.
The email body contains the totals and a per-case table with the result, duration and failure details.
For Gmail OAuth, enable the Gmail API and save the downloaded Desktop app client JSON as
`config/gmail_oauth_client.json`. Run `python main.py --authorize-gmail` and use the configured
Gmail account to grant consent. The authorization token is stored locally in `config/gmail_oauth_token.json`.
For Microsoft Graph, set `transport` to `microsoft_graph` and enter `graph_tenant_id`,
`graph_client_id` and the sender mailbox. Keep the certificate's private key in
`config/microsoft_graph_client.pfx` and upload its public certificate to the Entra app registration.
An Exchange Online admin must grant that app `Application Mail.Send` scoped to the sender mailbox.
Set `enabled` to true after a saved-report send succeeds.

For SMTP, set `transport` to `smtp` and save the sender's app password as `E2_SMTP_PASSWORD` in the local `.env` file.
Use `--no-email` for a run without delivery, or `--email` to request delivery explicitly.
The local CSV and test exit status are preserved if SMTP delivery fails. The run log records the delivery error.

To email an existing consolidated report without running tests, use

    python main.py --email-report 20261126-160849-0a05d923

## Local inputs for REST cases

The functions in each module build the operation, capture service-generated IDs, and check the expected response. No enabled REST case requires a named request slot. The default selection contains 225 REST cases. Removed IAM bucket-policy cases were TC018, TC199, TC200, TC202, TC203, TC205, TC206, and TC242. Existing IDs still match earlier reports. The runner reads real keys from `config/region_credentials.json`. Enter additional test identity keys locally in `config/rest_profiles.local.json`. Store regional settings in `config/rest_environment.local.json`. Each local file already has an entry for every configured region.

| Cases | Environment and behavior |
|---|---|
| TC010–TC014, TC024 | Provide the matching `read_only`, `upload_only`, or `assigned_bucket` profile. The first two must apply to newly created test buckets. TC012 also needs `assigned_bucket`, a real bucket the assigned identity can access. |
| TC015, TC032, TC033 | `assigned_bucket`. Use a key assigned to a specific QA bucket. The framework creates a different bucket with the regional owner key and expects the assigned key to be denied there. |
| TC042, TC050, TC096, TC103, TC122, TC149, TC158, TC177, TC195 | `read_only`. Choose Read only, turn on Allow Listing and grant access to the newly created QA buckets in the test region. |
| TC078, TC095, TC112 | `upload_only`. Choose Upload only, turn off Allow Listing and grant access to the newly created QA buckets in the test region. |
| TC017 | Two populated regions with different endpoints. The second receives a signed ListBuckets call. A case override named `other_region` selects a particular peer. |
| TC053 | The generated fixture `test_data/uploads/upload_single_put_5gib.bin` is exactly 5,368,709,120 bytes. The case uses one PUT and verifies the object with HEAD. |
| TC105, TC162–TC164, TC167–TC170, TC237 | Set `retention_seconds` to the approved maximum duration for these new versions. TC167–TC169 use COMPLIANCE, which prevents early deletion. TC169 waits for expiry. TC165 and TC171 verify a one-day GOVERNANCE bucket default and remove the default after the test. |

For a per-case override, copy the matching entry from `testdata/rest_inputs.example.json` to `testdata/rest_cases.json` and fill only the fields you want to override. You can also set `regions` by exact region name or supply a `variants` list under the regional entry. The active cases and expectations live in the Python functions.

Open `reports/consolidated/<run-id>.html` for region headings and per-case tables. Duration is the second column and failed cases have a failure reason. The matching consolidated CSV includes a region field for filtering. HTTP response details and blocked-case reasons are recorded in `reports/rest/<run-id>.jsonl` and `logs/<run-id>.log`. Exit codes are 0 for a successful suite, 1 when a case fails, and 2 when a required input is missing and no case failed.

AWS documents the [Object Lock rules](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html), [lifecycle date calculations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intro-lifecycle-rules.html), [access log delivery](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ServerLogs.html), and [S3 error codes](https://docs.aws.amazon.com/AmazonS3/latest/developerguide/ErrorResponses.html). E2 documents its supported operations in the [S3-compatible API reference](https://www.idrive.com/s3-storage-e2/s3-compatible-api).
