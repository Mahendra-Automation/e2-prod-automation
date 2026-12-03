from contextlib import closing
import csv
import io
from uuid import uuid4
from case_runtime import upload, Blocked


def select_records(ctx, target, query):
    response = ctx.call("select_object_content", dict(
        target, Expression=query, ExpressionType="SQL",
        InputSerialization={"CSV": {"FileHeaderInfo": "USE"}},
        OutputSerialization={"CSV": {}},
    ))
    records = bytearray()
    ended = False
    with closing(response["Payload"]) as stream:
        for event in stream:
            if "Records" in event:
                records.extend(event["Records"]["Payload"])
            ended |= "End" in event
    ctx.equal(ended, True, "Missing Select End event")
    return list(csv.reader(io.StringIO(records.decode("utf-8"))))

def select_csv(ctx, empty=False):
    default_csv = ctx.case_id == "TC217"
    sql = ctx.inputs.get("query") or (upload("select_query.sql").read_text(encoding="utf-8").strip() if default_csv else ctx.required("query"))
    with ctx.bucket() as bucket, ctx.object(bucket, "select_input.csv") as (params, _):
        response = ctx.call("select_object_content", dict(params, Expression=sql, ExpressionType="SQL",
            InputSerialization={"CSV":{"FileHeaderInfo":"USE"}},OutputSerialization={"CSV":{}}))
        records = bytearray()
        ended = False
        with closing(response["Payload"]) as stream:
            for event in stream:
                if "Records" in event:
                    records.extend(event["Records"]["Payload"])
                ended |= "End" in event
        ctx.equal(ended,True,"Missing End event")
        actual = list(csv.reader(io.StringIO(records.decode("utf-8"))))
        if empty:
            expected = []
        else:
            with upload(ctx.inputs.get("expected_file") or ("select_expected.csv" if default_csv else ctx.required("expected_file"))).open(encoding="utf-8",newline="") as expected_file:
                expected = list(csv.reader(expected_file))
        ctx.equal(actual,expected,"Selected CSV records differ")

def multipart_roundtrip(ctx, case):
    source = upload("upload_multipart.bin")
    part_size = 5 * 1024 * 1024
    if not part_size < source.stat().st_size <= 10000 * part_size:
        raise Blocked("Multipart input must exceed 5 MiB and fit in 10000 parts")
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket,"Key":uuid4().hex}
        active = dict(params,UploadId=ctx.call("create_multipart_upload",params)["UploadId"])
        completed = False
        try:
            with source.open("rb") as stream:
                parts = []
                while chunk := stream.read(part_size):
                    number = len(parts)+1
                    response = ctx.call("upload_part",dict(active,PartNumber=number,Body=chunk))
                    parts.append({"PartNumber":number,"ETag":response["ETag"]})
            ctx.call("complete_multipart_upload",dict(active,MultipartUpload={"Parts":parts}))
            completed = True
            ctx.compare_file(params,source.name)
            if case in (224,226):
                number = len(parts) if case == 226 else 2
                if case == 224 and len(parts)<3:
                    raise Blocked("Middle part requires more than 10 MiB")
                if case == 226 and source.stat().st_size % part_size == 0:
                    raise Blocked("Supply a short final part")
                reply = ctx.call("get_object",dict(params,PartNumber=number),206)
                with source.open("rb") as stream, closing(reply["Body"]) as body:
                    stream.seek((number-1)*part_size)
                    ctx.equal(body.read(),stream.read(part_size),"Part content mismatch")
        finally:
            if completed:
                ctx.call("delete_object",params,204)
            else:
                ctx.call("abort_multipart_upload",active,204)

def select_rejection(ctx, target, expression, expression_type, expected_code, *,
                     expected_status=None, message_contains=None):
    """Select may reject the HTTP request or emit an error after HTTP 200."""
    from botocore.exceptions import ClientError, EventStreamError
    from case_runtime import CheckFailed

    try:
        reply = ctx.client.select_object_content(
            **target, Expression=expression, ExpressionType=expression_type,
            InputSerialization={"CSV": {"FileHeaderInfo": "USE"}}, OutputSerialization={"CSV": {}},
        )
        status = reply["ResponseMetadata"]["HTTPStatusCode"]
        with closing(reply["Payload"]) as events:
            for _ in events:
                pass
    except ClientError as exc:
        detail = exc.response.get("Error", {})
        streamed = isinstance(exc, EventStreamError)
        actual_status = status if streamed else exc.response["ResponseMetadata"]["HTTPStatusCode"]
        ctx.code = f"{actual_status} {detail.get('Code', '')}"
        ctx.message = detail.get("Message") or str(exc)
        status_to_check = expected_status if expected_status is not None else (200 if streamed else 400)
        ctx.equal((actual_status, detail.get("Code")), (status_to_check, expected_code),
                  "Select rejection: " + ctx.message)
        if message_contains is not None:
            ctx.equal(message_contains in ctx.message, True,
                      f"Select error should contain {message_contains!r}; received {ctx.message!r}")
        ctx.history.append(ctx.code)
        return
    raise CheckFailed(str(status), f"Expected {expected_code}; Select completed successfully")
