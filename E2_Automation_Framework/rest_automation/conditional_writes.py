from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc064_update_with_current_etag(ctx):
    """Update with current ETag."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, original):
        with upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object", dict(params, Body=body, IfMatch=original["ETag"]))
        ctx.compare_file(params, "upload_replacement.bin")

tc064_update_with_current_etag.tc_id = "TC064"

def tc065_update_existing_with_wildcard(ctx):
    """Update existing with wildcard."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, original):
        with upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object", dict(params, Body=body, IfMatch="*"))
        ctx.compare_file(params, "upload_replacement.bin")

tc065_update_existing_with_wildcard.tc_id = "TC065"

def tc066_create_only_new_key(ctx):
    """Create only new key."""
    with ctx.bucket() as bucket, ctx.object(bucket, IfNoneMatch="*") as (params, reply):
        ctx.compare_file(params, "upload_primary.bin")

tc066_create_only_new_key.tc_id = "TC066"

def tc067_reject_stale_etag(ctx):
    """Reject stale ETag."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, first):
        with upload("upload_replacement.bin").open("rb") as body:
            second = ctx.call("put_object", dict(params, Body=body, IfMatch=first["ETag"]))
        ctx.equal(second["ETag"] != first["ETag"], True, "Expected distinct file revisions")
        with upload("upload_primary.bin").open("rb") as body:
            ctx.call("put_object",dict(params, Body=body, IfMatch=first["ETag"]),412,"PreconditionFailed")
        ctx.compare_file(params,"upload_replacement.bin")

tc067_reject_stale_etag.tc_id = "TC067"

def tc068_reject_duplicate_create_only(ctx):
    """Reject duplicate create only."""
    with ctx.bucket() as bucket, ctx.object(bucket) as (params, original):
        with upload("upload_replacement.bin").open("rb") as body:
            ctx.call("put_object", dict(params, Body=body, IfNoneMatch="*"), 412, "PreconditionFailed")
        ctx.compare_file(params, "upload_primary.bin")

tc068_reject_duplicate_create_only.tc_id = "TC068"

def tc069_reject_update_only_on_missing_key(ctx):
    """Reject update only on missing key."""
    with ctx.bucket() as bucket:
        with upload("upload_primary.bin").open("rb") as body:
            ctx.call("put_object", {"Bucket":bucket,"Key":uuid4().hex,"Body":body,"IfMatch":"*"}, 412, "PreconditionFailed")

tc069_reject_update_only_on_missing_key.tc_id = "TC069"

def tc070_concurrent_create_only(ctx):
    """Concurrent create only."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from contextlib import ExitStack
    from botocore.exceptions import ClientError
    from .s3_client import client_for
    
    with ctx.bucket() as bucket, ExitStack() as resources:
        target={"Bucket":bucket,"Key":uuid4().hex}
        guard={"IfNoneMatch":"*"}
        gate=Barrier(2)
        clients=[client_for(ctx.region,config=ctx.config) for _ in range(2)]
        for client in clients:
            ctx.attach_trace(client)
            resources.callback(client.close)
        def write(index,filename):
            with upload(filename).open("rb") as body:
                gate.wait(timeout=15)
                try:
                    reply=clients[index].put_object(**target,Body=body,**guard)
                except ClientError as exc:
                    reply=exc.response
                return filename,reply
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                jobs=[pool.submit(write,i,f) for i,f in enumerate(("upload_primary.bin","upload_replacement.bin"))]
                outcomes=[job.result() for job in jobs]
            statuses=sorted(reply["ResponseMetadata"]["HTTPStatusCode"] for _,reply in outcomes)
            ctx.equal(statuses,[200,412],"Expected exactly one committed conditional write; got "+str(statuses))
            winner=next(name for name,reply in outcomes if reply["ResponseMetadata"]["HTTPStatusCode"]==200)
            loser=next(reply for _,reply in outcomes if reply["ResponseMetadata"]["HTTPStatusCode"]==412)
            ctx.equal(loser["Error"]["Code"],"PreconditionFailed","Wrong service error on conditional conflict")
            ctx.compare_file(target,winner)
        finally:
            ctx.call("delete_object",target,204)

tc070_concurrent_create_only.tc_id = "TC070"

def tc071_concurrent_same_etag_writes(ctx):
    """Concurrent identical writes with the same ETag."""
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import ExitStack
    from threading import Barrier
    from botocore.exceptions import ClientError
    from .s3_client import client_for

    fixture = upload("upload_primary.bin")
    payload = fixture.read_bytes()
    writers = ("A", "B")

    with ctx.bucket() as bucket, ExitStack() as resources:
        target = {"Bucket": bucket, "Key": uuid4().hex}
        original = ctx.call("put_object", dict(target, Body=payload))
        resources.callback(ctx.call, "delete_object", target, 204)
        starting_etag = original["ETag"]
        current = ctx.call("head_object", target)
        ctx.equal(current["ETag"], starting_etag, "ETag immediately before concurrent writes")

        clients = []
        for _ in writers:
            client = resources.enter_context(closing(client_for(ctx.region, config=ctx.config)))
            ctx.attach_trace(client)
            ctx.call("head_object", target, client=client)
            clients.append(client)

        gate = Barrier(len(clients))

        def write(client, writer):
            sent = []

            def before_send(request, **kwargs):
                actual = request.headers.get("If-Match")
                if isinstance(actual, bytes):
                    actual = actual.decode("ascii")
                ctx.equal(actual, starting_etag, f"Writer {writer} outbound If-Match")
                sent.append(actual)
                if len(sent) == 1:
                    gate.wait(timeout=15)

            client.meta.events.register("before-send.s3.PutObject", before_send)
            try:
                reply = client.put_object(**target, Body=payload, IfMatch=starting_etag)
            except ClientError as exc:
                reply = exc.response
            ctx.equal(bool(sent), True, f"Writer {writer} signed request captured")
            response = reply["ResponseMetadata"]
            return {
                "writer": writer,
                "if_match": sent[0],
                "status": response["HTTPStatusCode"],
                "service_code": reply.get("Error", {}).get("Code"),
                "etag": reply.get("ETag"),
                "request_id": response.get("RequestId"),
            }

        with ThreadPoolExecutor(max_workers=len(clients)) as pool:
            futures = [pool.submit(write, client, name) for client, name in zip(clients, writers)]
            outcomes = [future.result() for future in futures]

        final = ctx.call("get_object", target)
        with closing(final["Body"]) as stream:
            final_bytes = stream.read()
        evidence = (f"fixture={fixture.name}, starting ETag={starting_etag}, "
                    f"writers={outcomes}, final ETag={final['ETag']}")
        if getattr(ctx, "logger", None):
            ctx.logger.info("%s | bucket=%s key=%s | %s", ctx.case_id, bucket, target["Key"], evidence)
        statuses = [item["status"] for item in outcomes]
        ctx.equal(statuses, [200, 200], f"Both identical writes must succeed. {evidence}")
        for item in outcomes:
            ctx.history.append(f"writer {item['writer']} HTTP {item['status']}")
            ctx.equal(item["etag"], starting_etag, f"Writer {item['writer']} must preserve ETag")
        ctx.equal(final["ETag"], starting_etag, "Stored ETag must be unchanged")
        ctx.equal(final_bytes, payload, "Stored bytes must match the original fixture")

tc071_concurrent_same_etag_writes.tc_id = "TC071"

def tc072_conditional_put_versus_delete(ctx):
    """Conditional PUT versus delete."""
    from .fixtures import race
    with ctx.bucket() as bucket, ctx.object(bucket) as (target,original):
        updated, deleted = race(ctx,
            ("put_object",dict(target,Body=b"conditional replacement",IfMatch=original["ETag"])),
            ("delete_object",target))
        ctx.equal(deleted[0],204,"Delete during conditional write")
        ctx.equal(updated[:2] in ((200,None),(409,"ConditionalRequestConflict"),(404,"NoSuchKey")),True,
                  f"Unexpected conditional PUT race outcome {updated[:2]}")

tc072_conditional_put_versus_delete.tc_id = "TC072"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc064_update_with_current_etag,
    tc065_update_existing_with_wildcard,
    tc066_create_only_new_key,
    tc067_reject_stale_etag,
    tc068_reject_duplicate_create_only,
    tc069_reject_update_only_on_missing_key,
    tc070_concurrent_create_only,
    tc071_concurrent_same_etag_writes,
    tc072_conditional_put_versus_delete,
]
