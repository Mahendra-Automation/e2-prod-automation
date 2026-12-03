from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc217_select_all_records(ctx):
    """Select all records."""
    from .flows import select_csv
    select_csv(ctx, empty=False)

tc217_select_all_records.tc_id = "TC217"

def tc218_project_columns_in_order(ctx):
    """Project columns in order."""
    import csv
    from .flows import select_records
    with upload("select_input.csv").open(encoding="utf-8",newline="") as source:
        expected=[[row["summary"],row["id"]] for row in csv.DictReader(source)]
    with ctx.bucket() as bucket, ctx.object(bucket,"select_input.csv") as (target,_):
        rows=select_records(ctx,target,"SELECT s.summary, s.id FROM S3Object s")
        ctx.equal(rows,expected,"Select CSV projection and column order")

tc218_project_columns_in_order.tc_id = "TC218"

def tc219_filter_matching_records(ctx):
    """Filter matching records."""
    import csv
    from .flows import select_records
    with upload("select_input.csv").open(encoding="utf-8",newline="") as source:
        expected=[[row["id"]] for row in csv.DictReader(source) if row["module"]=="buckets"]
    with ctx.bucket() as bucket, ctx.object(bucket,"select_input.csv") as (target,_):
        rows=select_records(ctx,target,"SELECT s.id FROM S3Object s WHERE s.module = 'buckets'")
        ctx.equal(rows,expected,"Select CSV filtering")

tc219_filter_matching_records.tc_id = "TC219"

def tc220_invalid_sql(ctx):
    """Invalid SQL."""
    from .flows import select_rejection
    with ctx.bucket() as bucket, ctx.object(bucket, "select_input.csv") as (target, _):
        select_rejection(ctx, target, "SELECT FROM S3Object", "SQL", "ParseSelectFailure",
                         expected_status=400, message_contains='unexpected "FROM"')

tc220_invalid_sql.tc_id = "TC220"

def tc221_invalid_select_type(ctx):
    """Invalid select type."""
    from .flows import select_rejection
    with ctx.bucket() as bucket, ctx.object(bucket, "select_input.csv") as (target, _):
        select_rejection(ctx, target, "SELECT * FROM S3Object", "INVALID", "InvalidExpressionType")

tc221_invalid_select_type.tc_id = "TC221"

def tc222_zero_matching_records(ctx):
    """Zero matching records."""
    from .flows import select_records
    with ctx.bucket() as bucket, ctx.object(bucket,"select_input.csv") as (target,_):
        rows=select_records(ctx,target,"SELECT s.id FROM S3Object s WHERE 1 = 0")
        ctx.equal(rows,[],"Zero matching records")

tc222_zero_matching_records.tc_id = "TC222"

def tc223_quoted_csv_fields(ctx):
    """Quoted CSV fields."""
    from .flows import select_records
    with ctx.bucket() as bucket:
        target={"Bucket":bucket,"Key":"quoted.csv"}
        data=b'id,summary\n1,"comma, and ""quotes"""\n'
        ctx.call("put_object",dict(target,Body=data))
        try:
            rows=select_records(ctx,target,"SELECT s.summary FROM S3Object s")
            ctx.equal(rows,[['comma, and "quotes"']],"Quoted CSV field")
        finally:
            ctx.call("delete_object",target,204)

tc223_quoted_csv_fields.tc_id = "TC223"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc217_select_all_records,
    tc218_project_columns_in_order,
    tc219_filter_matching_records,
    tc220_invalid_sql,
    tc221_invalid_select_type,
    tc222_zero_matching_records,
    tc223_quoted_csv_fields,
]
