# E2 automation framework

Edit `TESTS_TO_RUN` near the top of `main.py`. Use one of these examples.

| Selection | Cases run |
|---|---|
| `TESTS_TO_RUN = ["buckets"]` | Every enabled function in the buckets module's `CASES` list |
| `TESTS_TO_RUN = ["buckets[tc019_create_dated_regional_bucket]"]` | Only TC019, as long as it is enabled in the buckets module's `CASES` list |
| `TESTS_TO_RUN = ["buckets[tc019_create_dated_regional_bucket]", "objects"]` | TC019, then all enabled object cases |

Remove or comment out other entries in `TESTS_TO_RUN` when you want just one case. Repeat the bracket syntax in another entry to select another individual case. Duplicate functions run once per region and configured variant.

Without `--region`, the REST runner uses every configured region with both credentials present. Use `--region Singapore-2` to restrict the run to Singapore-2.

    python main.py --list-modules
    python main.py --list-cases
    python main.py
    python main.py --region Singapore-2
    python main.py --rest --rest-modules buckets,objects
    python main.py --rest --rest-modules "buckets[tc019_create_dated_regional_bucket]" --region Singapore-2 --list-cases
    python main.py --ui --ui-modules buckets

The explicit suite flags override the file-based selection for that invocation.

See docs/RUN_CASES.md for inputs and email, and docs/case_catalog.tsv for implementation status. Supply files under test_data/uploads using REFERENCES.md.

REST case functions use signed path-style S3 HTTP requests. TC046 in rest_automation/objects.py shows a PUT, HEAD, GET/content comparison, and cleanup. docs/RUN_CASES.md describes regional prerequisites, case overrides, outcomes, timing and signed-request trace files.

Each run prints its log location and saves a log in `logs/`. Case start and finish lines carry the timestamps. Failed cases appear at ERROR level with the expected and actual values when an assertion differs. Match the log filename to the same run ID in `reports/consolidated/` and `reports/rest/`.

The console and log file show an “Entered module” message before the first case in each selected module for each region. Every message includes the logging call's filename and line number in brackets. “Test to run” shows the function name and source location. Each REST request produces one DEBUG detail line in the saved log with its operation, HTTP code, and service message. The case outcome appears separately after validation. An expected HTTP rejection can still pass the case.

Bucket-scoped request logs also show `bucket=<name>`. If a case creates a bucket, the name first appears on the create request, then on the uploads and other requests that use it.
