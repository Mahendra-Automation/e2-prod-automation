"""Wire-level variations used only by specific S3 conformance cases."""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from hashlib import sha256
from urllib.parse import unquote, urlsplit, urlunsplit
import xml.etree.ElementTree as ET
from case_runtime import Blocked, CheckFailed, upload
from run_logging import OperationLog

def raw_request(run, name, method, variant):
    import http.client
    import os
    import ssl
    from botocore.auth import S3SigV4Auth
    from botocore.awsrequest import AWSRequest
    from .requests import safe_url
    entry=run.data[name]
    params=run.resolve(entry["params"])
    endpoint=run.ctx.config["endpoints"][run.ctx.region].rstrip("/")
    path=params.get("path")
    if not isinstance(path,str) or not path.startswith("/") or path.startswith("//"):
        raise Blocked("Provide a regional endpoint-relative path starting with /")
    body=params.get("body",b"")
    if isinstance(body,str):
        body=body.encode()
    headers=dict(params.get("headers",{}))
    headers["X-Amz-Content-SHA256"]=sha256(body).hexdigest()
    url=endpoint+path
    signer=run.signed_client(entry)._request_signer
    credentials = signer._credentials.get_frozen_credentials()
    auth=S3SigV4Auth(credentials,"s3",run.ctx.config["region_codes"][run.ctx.region])
    request=AWSRequest(method=method,url=url,data=body,headers=headers)
    if variant=="clock":
        timestamp=datetime.fromisoformat(params["timestamp"])
        if timestamp.tzinfo is None:
            raise Blocked("Supply timezone-aware signing timestamp")
        request.context["timestamp"]=timestamp.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        auth._modify_request_before_signing(request)
        canonical=auth.canonical_request(request)
        signature=auth.signature(auth.string_to_sign(request,canonical),request)
        auth._inject_signature_to_request(request,signature)
    else:
        auth.add_auth(request)
    if variant=="change_body":
        if not body: raise Blocked("Supply nonempty upload file")
        request.data=bytes([body[0]^1])+body[1:]
    prepared=request.prepare()
    parts = urlsplit(endpoint)
    if parts.scheme != "https":
        raise Blocked("Signed conformance requests require an HTTPS endpoint")
    trust = ssl.create_default_context(cafile=os.environ.get("AWS_CA_BUNDLE") or None)
    session = http.client.HTTPSConnection(parts.hostname, parts.port, timeout=30, context=trust)
    bucket = unquote(urlsplit(path).path.lstrip("/").split("/", 1)[0])
    operation = OperationLog(
        run.ctx, "PutObject" if method == "PUT" and body else f"raw {method}",
        (credentials.access_key, credentials.secret_key, credentials.token),
        bucket=bucket,
    )
    try:
        event = {"method": method, "url": safe_url(url)}
        if bucket:
            event["bucket"] = bucket
        run.ctx.exchanges.append(event)
        try:
            # http.client sends the exact request target, including TC059's invalid percent escape.
            session.request(method, parts.path.rstrip("/") + path, body=prepared.body, headers=dict(prepared.headers))
            reply = session.getresponse()
            content = reply.read()
        except Exception as exc:
            operation.finish(exception=exc)
            raise
        run.ctx.exchanges.append({"status":reply.status})
        response={"ResponseMetadata":{"HTTPStatusCode":reply.status},"Headers":dict(reply.headers)}
        if reply.status>=400:
            try:
                xml=ET.fromstring(content)
                response["Error"]={"Code":xml.findtext("Code") or str(reply.status),
                                   "Message":xml.findtext("Message") or ""}
            except ET.ParseError:
                response["Error"]={"Code":str(reply.status),"Message":""}
        detail = response.get("Error", {})
        operation.finish(reply.status, detail.get("Message"), detail.get("Code", ""))
        negative = entry["expect"]["status"] >= 400
        run.verify(name,response,negative)
        if not negative and reply.status>=400:
            raise CheckFailed(str(reply.status),"Expected successful signed request")
    finally:
        session.close()

def interrupted_upload(run,name):
    """Stop the body stream after a user-selected byte offset. Never send a complete upload."""
    entry=run.data[name]
    spec=entry["params"]
    path=upload(spec["filename"])
    stop=int(spec["interrupt_after_bytes"])
    if not 0<stop<path.stat().st_size:
        raise Blocked("Interruption offset must be inside the test file")
    client=run.signed_client(entry)
    import http.client
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest
    from urllib.parse import quote
    endpoint=run.ctx.config["endpoints"][run.ctx.region]
    url=endpoint.rstrip("/")+"/"+quote(spec["Bucket"],safe="")+"/"+quote(spec["Key"],safe="/")
    with path.open("rb") as source:
        digest=sha256()
        for chunk in iter(lambda:source.read(1024*1024),b""):
            digest.update(chunk)
        source.seek(0)
        request=AWSRequest(method="PUT",url=url,headers={"Content-Length":str(path.stat().st_size),"X-Amz-Content-SHA256":digest.hexdigest()})
        creds=client._request_signer._credentials.get_frozen_credentials()
        SigV4Auth(creds,"s3",run.ctx.config["region_codes"][run.ctx.region]).add_auth(request)
        parts=urlsplit(url)
        conn=http.client.HTTPSConnection(parts.hostname,parts.port,timeout=30)
        operation = OperationLog(run.ctx, "interrupted upload", bucket=spec["Bucket"])
        try:
            conn.putrequest("PUT",parts.path)
            for k,v in request.headers.items(): conn.putheader(k,v)
            conn.endheaders()
            remaining=stop
            while remaining:
                chunk=source.read(min(65536,remaining))
                conn.send(chunk)
                remaining-=len(chunk)
        except Exception as exc:
            operation.finish(exception=exc)
            raise
        finally:
            conn.close()
        operation.finish(message="Connection closed intentionally before upload completed")
    run.ctx.code="LOCAL_DISCONNECT"
    run.ctx.message="Closed connection after sending the configured prefix"

def signed_case_request(ctx, method, path, *, body=b"", status=200, error=None, variant="standard", timestamp=None):
    from base64 import b64encode
    from hashlib import md5
    from .requests import Requests

    headers = {}
    if body and "?" in path:
        headers = {"Content-Type": "application/xml",
                   "Content-MD5": b64encode(md5(body, usedforsecurity=False).digest()).decode("ascii")}
    params = {"path": path, "body": body, "headers": headers}
    if timestamp is not None:
        params["timestamp"] = timestamp.isoformat()
    with Requests(ctx) as run:
        run.data = {"request": {"params": params, "expect": {"status": status, "error": error}}}
        raw_request(run, "request", method, variant)
