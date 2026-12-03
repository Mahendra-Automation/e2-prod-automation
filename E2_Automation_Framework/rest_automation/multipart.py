from contextlib import closing
from uuid import uuid4
from case_runtime import Blocked, upload


def tc127_initiate_upload(ctx):
    """Initiate upload."""
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket,"Key":uuid4().hex}
        uid = ctx.call("create_multipart_upload", params)["UploadId"]
        active = dict(params, UploadId=uid)
        try:
            ctx.equal(ctx.call("list_parts",active).get("Parts",[]),[],"Unexpected parts")
            listing = ctx.call("list_multipart_uploads",{"Bucket":bucket})
            ctx.equal(uid in [u["UploadId"] for u in listing.get("Uploads",[])],True,"Missing active upload")
        finally:
            ctx.call("abort_multipart_upload",active,204)
        ctx.call("list_parts",active,404,"NoSuchUpload")

tc127_initiate_upload.tc_id = "TC127"

def tc128_upload_file_parts(ctx):
    """Upload file parts."""
    from .flows import multipart_roundtrip
    multipart_roundtrip(ctx, 128)

tc128_upload_file_parts.tc_id = "TC128"

def tc129_list_parts_and_uploads(ctx):
    """List parts and uploads."""
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket,"Key":uuid4().hex}
        uid = ctx.call("create_multipart_upload", params)["UploadId"]
        active = dict(params, UploadId=uid)
        try:
            ctx.equal(ctx.call("list_parts",active).get("Parts",[]),[],"Unexpected parts")
            listing = ctx.call("list_multipart_uploads",{"Bucket":bucket})
            ctx.equal(uid in [u["UploadId"] for u in listing.get("Uploads",[])],True,"Missing active upload")
        finally:
            ctx.call("abort_multipart_upload",active,204)
        ctx.call("list_parts",active,404,"NoSuchUpload")

tc129_list_parts_and_uploads.tc_id = "TC129"

def tc130_invalid_upload_id(ctx):
    """Invalid upload ID."""
    from .fixtures import multipart
    with multipart(ctx) as (_, active):
        ctx.call("list_parts", active)
        invalid = dict(active, UploadId=uuid4().hex, PartNumber=1, Body=b"part")
        ctx.call("upload_part", invalid, 404, "NoSuchUpload")

tc130_invalid_upload_id.tc_id = "TC130"

def tc131_invalid_part_number(ctx):
    """Invalid part number."""
    from .fixtures import multipart
    with multipart(ctx) as (_, active):
        for number in (0, 10001):
            ctx.call("upload_part", dict(active, PartNumber=number, Body=b"part"), 400, "InvalidArgument")

tc131_invalid_part_number.tc_id = "TC131"

def tc132_incorrect_part_checksum(ctx):
    """Incorrect part checksum."""
    from .fixtures import multipart
    from .standard_inputs import bad_md5
    with multipart(ctx) as (_, active):
        data = upload("upload_primary.bin").read_bytes()
        ctx.call("upload_part", dict(active,PartNumber=1,Body=data,ContentMD5=bad_md5(data)), 400, "BadDigest")
        ctx.equal(ctx.call("list_parts", active).get("Parts", []), [], "Bad part was stored")

tc132_incorrect_part_checksum.tc_id = "TC132"

def tc133_upload_out_of_order(ctx):
    """Upload out of order."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target,active), upload("upload_multipart.bin").open("rb") as source:
        first=source.read(5*1024*1024)
        second=source.read()
        p2=part(ctx,active,2,second)
        p1=part(ctx,active,1,first)
        ctx.call("complete_multipart_upload",dict(active,MultipartUpload={"Parts":[p1,p2]}))
        ctx.compare_file(target,"upload_multipart.bin")

tc133_upload_out_of_order.tc_id = "TC133"

def tc134_replace_part_number(ctx):
    """Replace part number."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target,active):
        for filename in ("upload_primary.bin","upload_replacement.bin"):
            with upload(filename).open("rb") as source:
                latest=part(ctx,active,1,source)
        listing=ctx.call("list_parts",active)["Parts"]
        ctx.equal([(r["PartNumber"],r["ETag"]) for r in listing],[(1,latest["ETag"])],"Part replacement mismatch")
        ctx.call("complete_multipart_upload",dict(active,MultipartUpload={"Parts":[latest]}))
        ctx.compare_file(target,"upload_replacement.bin")

tc134_replace_part_number.tc_id = "TC134"

def tc135_multipart_size_and_count_limits(ctx):
    """Multipart size and count limits."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target, active), upload("upload_multipart.bin").open("rb") as source:
        # S3 permits a 5 MiB non-final part and a smaller final part.
        first = part(ctx, active, 1, source.read(5*1024*1024))
        last = part(ctx, active, 10000, source.read())
        ctx.call("complete_multipart_upload", dict(active, MultipartUpload={"Parts":[first,last]}))
        ctx.compare_file(target, "upload_multipart.bin")

tc135_multipart_size_and_count_limits.tc_id = "TC135"

def tc136_complete_and_compare_bytes(ctx):
    """Complete and compare bytes."""
    from .flows import multipart_roundtrip
    multipart_roundtrip(ctx, 136)

tc136_complete_and_compare_bytes.tc_id = "TC136"

def tc137_abort_active_upload(ctx):
    """Abort active upload."""
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket,"Key":uuid4().hex}
        uid = ctx.call("create_multipart_upload", params)["UploadId"]
        active = dict(params, UploadId=uid)
        try:
            ctx.equal(ctx.call("list_parts",active).get("Parts",[]),[],"Unexpected parts")
            listing = ctx.call("list_multipart_uploads",{"Bucket":bucket})
            ctx.equal(uid in [u["UploadId"] for u in listing.get("Uploads",[])],True,"Missing active upload")
        finally:
            ctx.call("abort_multipart_upload",active,204)
        ctx.call("list_parts",active,404,"NoSuchUpload")

tc137_abort_active_upload.tc_id = "TC137"

def tc138_copy_ranges_into_parts(ctx):
    """Copy ranges into parts."""
    from .fixtures import multipart
    with multipart(ctx) as (dest,active), ctx.object(dest["Bucket"],"upload_multipart.bin") as (source,_):
        size=upload("upload_multipart.bin").stat().st_size
        parts=[]
        for number,start in enumerate(range(0,size,5*1024*1024),1):
            end=min(size,start+5*1024*1024)-1
            reply=ctx.call("upload_part_copy",dict(active,PartNumber=number,CopySource=source,CopySourceRange=f"bytes={start}-{end}"))
            parts.append({"PartNumber":number,"ETag":reply["CopyPartResult"]["ETag"]})
        ctx.call("complete_multipart_upload",dict(active,MultipartUpload={"Parts":parts}))
        ctx.compare_file(dest,"upload_multipart.bin")

tc138_copy_ranges_into_parts.tc_id = "TC138"

def tc139_wrong_completion_etag(ctx):
    """Wrong completion ETag."""
    from .fixtures import multipart, part
    with multipart(ctx) as (_, active):
        uploaded = part(ctx, active, 1, b"part")
        bad = dict(uploaded, ETag='"' + uuid4().hex + '"')
        ctx.call("complete_multipart_upload", dict(active, MultipartUpload={"Parts":[bad]}), 400, "InvalidPart")

tc139_wrong_completion_etag.tc_id = "TC139"

def tc140_invalid_order_or_undersized_part(ctx):
    """Invalid order or undersized part."""
    from .fixtures import multipart, part
    with multipart(ctx) as (_, active):
        first = part(ctx, active, 1, b"small non-final part")
        second = part(ctx, active, 2, b"final")
        ctx.call("complete_multipart_upload", dict(active,MultipartUpload={"Parts":[second,first]}), 400, "InvalidPartOrder")
        ctx.call("complete_multipart_upload", dict(active,MultipartUpload={"Parts":[first,second]}), 400, "EntityTooSmall")

tc140_invalid_order_or_undersized_part.tc_id = "TC140"

def tc141_invalid_copy_source_range(ctx):
    """Invalid copy source range."""
    from .fixtures import multipart
    with multipart(ctx) as (target, active), ctx.object(target["Bucket"], "upload_multipart.bin") as (source, _):
        length = upload("upload_multipart.bin").stat().st_size
        ctx.call("upload_part_copy", dict(active,PartNumber=1,CopySource=source,CopySourceRange=f"bytes={length}-{length+1}"),
                 416, "InvalidRange", "The requested range is not satisfiable")

tc141_invalid_copy_source_range.tc_id = "TC141"

def tc142_repeat_completion(ctx):
    """Repeat completion."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target, active):
        uploaded = part(ctx, active, 1, upload("upload_primary.bin").read_bytes())
        params = dict(active, MultipartUpload={"Parts":[uploaded]})
        ctx.call("complete_multipart_upload", params)
        ctx.call("complete_multipart_upload", params, 404, "NoSuchUpload")
        ctx.compare_file(target, "upload_primary.bin")

tc142_repeat_completion.tc_id = "TC142"

def tc143_abort_during_completion(ctx):
    """Abort during completion."""
    from .fixtures import multipart, part, race
    with multipart(ctx) as (target,active):
        uploaded=part(ctx,active,1,upload("upload_primary.bin").read_bytes())
        finished, aborted=race(ctx,("complete_multipart_upload",dict(active,MultipartUpload={"Parts":[uploaded]})),("abort_multipart_upload",active))
        observed=(finished[:2],aborted[:2])
        allowed=(((200,None),(404,"NoSuchUpload")),((404,"NoSuchUpload"),(204,None)))
        ctx.equal(observed in allowed,True,f"Completion/abort race returned {observed}; expected {allowed}")
        if finished[0]==200:
            ctx.compare_file(target,"upload_primary.bin")
        else:
            ctx.call("head_object",target,404,"404")

tc143_abort_during_completion.tc_id = "TC143"

def tc144_failed_upload_cleanup(ctx):
    """Failed upload cleanup."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target, active):
        part(ctx, active, 1, b"remaining part")
        ctx.call("abort_multipart_upload", active, 204)
        ctx.call("list_parts", active, 404, "NoSuchUpload")
        ctx.call("head_object", target, 404, "404")
        response = ctx.call("list_multipart_uploads", {"Bucket":target["Bucket"]})
        ctx.equal(active["UploadId"] in [entry["UploadId"] for entry in response.get("Uploads",[])], False, "Aborted upload is still listed")

tc144_failed_upload_cleanup.tc_id = "TC144"

def tc224_read_middle_part(ctx):
    """Read middle part."""
    from .flows import multipart_roundtrip
    multipart_roundtrip(ctx, 224)

tc224_read_middle_part.tc_id = "TC224"

def tc225_invalid_get_part_numbers(ctx):
    """Invalid GET part numbers."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target, active):
        uploaded = part(ctx, active, 1, b"visible multipart object")
        ctx.call("complete_multipart_upload", dict(active,MultipartUpload={"Parts":[uploaded]}))
        for number in (0,10001):
            ctx.call("get_object", dict(target, PartNumber=number), 400, "InvalidArgument")

tc225_invalid_get_part_numbers.tc_id = "TC225"

def tc226_read_short_final_part(ctx):
    """Read short final part."""
    from .flows import multipart_roundtrip
    multipart_roundtrip(ctx, 226)

tc226_read_short_final_part.tc_id = "TC226"

def tc227_filter_active_uploads(ctx):
    """Filter active uploads."""
    with ctx.bucket() as bucket:
        uploads = []
        try:
            for key in ("included/upload", "excluded/upload"):
                target={"Bucket":bucket,"Key":key}
                uploads.append(dict(target,UploadId=ctx.call("create_multipart_upload",target)["UploadId"]))
            response=ctx.call("list_multipart_uploads",{"Bucket":bucket,"Prefix":"included/"})
            ctx.equal([(entry["Key"],entry["UploadId"]) for entry in response.get("Uploads",[])],
                      [(uploads[0]["Key"],uploads[0]["UploadId"])],"Filtered uploads")
        finally:
            for target in uploads:
                ctx.call("abort_multipart_upload",target,204)

tc227_filter_active_uploads.tc_id = "TC227"

def tc228_paginate_same_key_uploads(ctx):
    """Paginate same key uploads."""
    with ctx.bucket() as bucket:
        target={"Bucket":bucket,"Key":uuid4().hex}
        uploads=[]
        try:
            for _ in range(2):
                uploads.append(ctx.call("create_multipart_upload",target)["UploadId"])
            page=ctx.call("list_multipart_uploads",{"Bucket":bucket,"MaxUploads":1})
            ctx.equal(page["IsTruncated"],True,"Expected truncated upload list")
            next_page=ctx.call("list_multipart_uploads",{"Bucket":bucket,"MaxUploads":1,"KeyMarker":page["NextKeyMarker"],"UploadIdMarker":page["NextUploadIdMarker"]})
            ctx.equal(sorted(x["UploadId"] for x in page["Uploads"]+next_page["Uploads"]),sorted(uploads),"Pagination lost or duplicated an upload")
        finally:
            for uid in uploads:
                ctx.call("abort_multipart_upload",dict(target,UploadId=uid),204)

tc228_paginate_same_key_uploads.tc_id = "TC228"

def tc229_list_before_first_part(ctx):
    """List before first part."""
    with ctx.bucket() as bucket:
        params = {"Bucket":bucket,"Key":uuid4().hex}
        uid = ctx.call("create_multipart_upload", params)["UploadId"]
        active = dict(params, UploadId=uid)
        try:
            ctx.equal(ctx.call("list_parts",active).get("Parts",[]),[],"Unexpected parts")
            listing = ctx.call("list_multipart_uploads",{"Bucket":bucket})
            ctx.equal(uid in [u["UploadId"] for u in listing.get("Uploads",[])],True,"Missing active upload")
        finally:
            ctx.call("abort_multipart_upload",active,204)
        ctx.call("list_parts",active,404,"NoSuchUpload")

tc229_list_before_first_part.tc_id = "TC229"

def tc230_wrong_upload_etag(ctx):
    """Wrong upload ETag."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target, active):
        original = part(ctx, active, 1, b"original part")
        replacement = part(ctx, active, 1, b"replacement part")
        ctx.equal(original["ETag"] == replacement["ETag"], False, "Part overwrite must return a different ETag")
        ctx.call("complete_multipart_upload", dict(active,MultipartUpload={"Parts":[original]}), 400, "InvalidPart")

tc230_wrong_upload_etag.tc_id = "TC230"

def tc251_abort_one_same_key_upload(ctx):
    """Abort one same key upload."""
    from .fixtures import multipart, part
    with multipart(ctx) as (target,keep):
        abort=dict(target,UploadId=ctx.call("create_multipart_upload",target)["UploadId"])
        try:
            with upload("upload_primary.bin").open("rb") as source:
                first=part(ctx,keep,1,source)
            with upload("upload_replacement.bin").open("rb") as source:
                part(ctx,abort,1,source)
        finally:
            ctx.call("abort_multipart_upload",abort,204)
        ctx.call("complete_multipart_upload",dict(keep,MultipartUpload={"Parts":[first]}))
        ctx.compare_file(target,"upload_primary.bin")

tc251_abort_one_same_key_upload.tc_id = "TC251"


# Run order for this module. Comment any function to skip that case.
CASES = [
    tc127_initiate_upload,
    tc128_upload_file_parts,
    tc129_list_parts_and_uploads,
    tc130_invalid_upload_id,
    tc131_invalid_part_number,
    tc132_incorrect_part_checksum,
    tc133_upload_out_of_order,
    tc134_replace_part_number,
    tc135_multipart_size_and_count_limits,
    tc136_complete_and_compare_bytes,
    tc137_abort_active_upload,
    tc138_copy_ranges_into_parts,
    tc139_wrong_completion_etag,
    tc140_invalid_order_or_undersized_part,
    tc141_invalid_copy_source_range,
    tc142_repeat_completion,
    tc143_abort_during_completion,
    tc144_failed_upload_cleanup,
    tc224_read_middle_part,
    tc225_invalid_get_part_numbers,
    tc226_read_short_final_part,
    tc227_filter_active_uploads,
    tc228_paginate_same_key_uploads,
    tc229_list_before_first_part,
    tc230_wrong_upload_etag,
    tc251_abort_one_same_key_upload,
]
