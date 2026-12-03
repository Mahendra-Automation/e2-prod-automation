# FAQ mapped automation cases

Source: [IDrive e2 General FAQ](https://www.idrive.com/s3-storage-e2/faq) and its linked FAQ sections. API tests below use S3-compatible endpoints and region keys; console workflows are separate UI modules.

## REST modules (`rest_automation/`)

| Module | Case coverage | Inputs / effects |
|---|---|---|
| `authentication` | Authenticate/list buckets in each region with populated keys | User-owned keys and manually enabled regions |
| `buckets` | Create or reuse a date-stamped region bucket; verify bucket access | Creates one bucket per populated region; bucket names use configured prefix + region + current date |
| `objects` | Upload each manifest-listed file, download and compare bytes, delete temporary object | Requires real files from `test_data/uploads/` and manifest; leaves dated bucket in place |
| `unsupported_s3` | Verify Bucket/Object ACL, BucketAnalytics, BucketMetrics, and BucketRequestPayment calls are rejected by the service | FAQ documents these as unsupported; assertions require a client error and do not assume an error string |

## UI modules (`ui_automation/`)

Each module runs user-supplied browser steps. Until its URL, selectors and steps are provided, pytest marks that module skipped rather than guessing controls or outcomes.

| Module | FAQ feature / proposed cases |
|---|---|
| `dashboard_regions` | Dashboard counts; view/enable regions |
| `buckets` | Create/configure/manage buckets; tags, CORS and lifecycle settings |
| `objects` | Upload, list, retrieve, copy/move, rename, overwrite, delete, versions, checksum, lock/retention and audit logging |
| `users` | Invite users; configure/change bucket permissions; cancel users |
| `activity_logs` | View account activity and export logs as PDF |
| `access_keys` | Create keys, set expiry/permissions/listing/bucket scope; inspect/manage keys |
| `security_2fa` | Configure two-factor authentication and security settings |
| `profile` | Update profile/password/email and verify email change |
| `billing` | View billing, invoice download, payment settings |
| `preferences` | Configure storage/egress thresholds and renewal notifications |
| `replication` | Create, inspect, pause, resume, edit and delete replication jobs; verify source/destination versioning prerequisites |
| `event_notifications` | Configure SNS/SQS/webhook destinations and bucket events |
| `cloud_migration` | Cloud migration workflow |
| `sso` | Single sign-on configuration/validation |
| `account_management` | Account-level settings and management |
| `third_party_apps` | S3-compatible integration UI/help workflow |
| `pricing`, `reseller`, `e2_mcp`, `security_token_service` | FAQ-linked public or integration feature pages/workflows |

The UI step runner supports `goto`, `click`, `fill`, `visible`, `text`, and `screenshot`. The FAQ describes features but does not provide environment URLs, DOM selectors, test identities, uploaded files, workflow values, or expected page text; those remain user-provided inputs.
