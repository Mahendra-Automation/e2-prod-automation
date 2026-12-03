These are local QA fixtures derived from the approved case inventory. No account data or credentials are included. Existing files are preserved. The multipart file has two 5 MiB parts and a final 1 KiB part. The CSV expectation is for select_query.sql only. Supply separate expected results for other queries.

- upload_primary.bin
- upload_replacement.bin
- upload_empty.bin
- upload_multipart.bin
- select_input.csv
- select_expected.csv
- select_query.sql

TC053 requires `upload_single_put_5gib.bin` of exactly 5,368,709,120 bytes. The generated fixture is a synthetic sparse file that reads as zero bytes throughout. Running TC053 sends the full 5 GiB to E2. The case streams it with one PUT and checks the length and ETag with HEAD.

From the framework directory, create the zero-filled TC053 fixture if it is missing. This command leaves an existing file intact.

```powershell
python -c "from pathlib import Path; file = Path('test_data/uploads/upload_single_put_5gib.bin').open('xb'); file.truncate(5 * 1024**3); file.close()"
```
