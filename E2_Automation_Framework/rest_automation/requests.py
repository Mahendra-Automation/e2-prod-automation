"""Per-case request data, signed S3 operations and assertions shared by REST modules."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from http import HTTPStatus
import json
from threading import Barrier
from time import monotonic, sleep
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError
from uuid import uuid4
from case_runtime import ROOT, Blocked, CheckFailed, upload
from .bucket_names import new_bucket_name
from run_logging import OperationLog

def field(value, path):
    for part in path.split("."):
        value = value[int(part)] if isinstance(value,list) else value[part]
    return value

def safe_url(url):
    parts = urlsplit(url)
    return urlunsplit((parts.scheme,parts.netloc,parts.path,"",""))

class Requests:
    def __init__(self, ctx):
        self.ctx = ctx
        self.data = ctx.inputs.get("requests", {})
        self.saved = {"region":ctx.region, "run_id":uuid4().hex,
                      "endpoint":ctx.config["endpoints"].get(ctx.region),
                      "bucket":new_bucket_name(ctx.config["region_codes"].get(ctx.region))}
        self.clients = {}
        self.started_at = datetime.now(timezone.utc)

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.close()

    def audit_log(self,name):
        # Search a supplied same-region audit bucket and prefix for this run's record.
        import gzip
        entry=self.data[name]
        params=self.resolve(entry["params"])
        needles=[str(self.resolve(s)).encode() for s in entry["expect"]["contains"]]
        if not needles or not all(needles):
            raise Blocked("Supply a correlation value for the audit event")
        client=self.signed_client(entry)
        end=monotonic()+float(entry["timeout_seconds"])
        seen=set()
        while True:
            for page in client.get_paginator("list_objects_v2").paginate(Bucket=params["Bucket"],Prefix=params["Prefix"]):
                for item in page.get("Contents",[]):
                    token=(item["Key"],item["ETag"])
                    if token in seen or item["LastModified"] < self.started_at.replace(microsecond=0): continue
                    reply=client.get_object(Bucket=params["Bucket"],Key=item["Key"])
                    with closing(reply["Body"]) as body:
                        raw=body.read()
                    if raw.startswith(bytes([31,139])): raw=gzip.decompress(raw)
                    if any(all(n in line for n in needles) for line in raw.splitlines()):
                        self.verify(name,reply)
                        return
                    seen.add(token)
            if monotonic()>=end:
                raise CheckFailed("AUDIT_TIMEOUT","Matching audit record did not arrive before deadline")
            sleep(min(float(entry["interval_seconds"]),max(0,end-monotonic())))

    def prepare(self, names):
        def incomplete(v):
            if isinstance(v,dict):
                return any(incomplete(x) for x in v.values())
            if isinstance(v,list):
                return any(incomplete(x) for x in v)
            return v is None
        for name in names:
            entry = self.data.get(name)
            if not isinstance(entry, dict) or not isinstance(entry.get("params"),dict) or not isinstance(entry.get("expect"),dict):
                raise Blocked(f"{self.ctx.case_id}: fill requests.{name} from testdata/rest_inputs.example.json")
            expected = entry["expect"]
            if incomplete(entry) or type(expected.get("status")) is not int:
                raise Blocked(f"{self.ctx.case_id}.{name}: supply missing values or remove optional fields")
            if expected["status"] >= 400 and name not in ("preflight","observe") and not expected.get("error"):
                raise Blocked(f"{name}: supply expected service error")
            if 200 <= expected["status"] < 300 and name.startswith(("list_","get_","head_","poll_","observe","preflight","audit")) and not any(expected.get(k) for k in ("file","equals","contains","excludes","absent_headers")):
                raise Blocked(f"{name}: supply expected response fields, bytes or event evidence")
            if entry.get("interval_seconds",1)<=0 or entry.get("timeout_seconds",1)<=0:
                raise Blocked(f"{name}: observation window and interval must be positive")
        if self.ctx.case_id in ("TC070","TC071"):
            writes=[self.data[n] for n in names if n.startswith("put_object")]
            guard="IfNoneMatch" if self.ctx.case_id=="TC070" else "IfMatch"
            if len(writes)!=2 or any(not w["params"].get(guard) for w in writes):
                raise Blocked("Both writers need the case's conditional header")
            targets=[(w["params"].get("Bucket"),w["params"].get("Key"),w["params"].get(guard)) for w in writes]
            if targets[0]!=targets[1]:
                raise Blocked("Conditional race requires the same key and precondition")
            if guard=="IfNoneMatch" and targets[0][-1]!="*":
                raise Blocked("Create-only race requires IfNoneMatch=*")
        if self.ctx.case_id=="TC007":
            first,second=[self.data[n] for n in names]
            if first["expect"]["status"]!=200 or second["expect"]["status"]<400 or first["params"]["timestamp"]==second["params"]["timestamp"]:
                raise Blocked("Supply distinct in-window and out-of-window timestamps and their expected outcomes")
        if self.ctx.case_id=="TC225":
            if [self.data[n]["params"].get("PartNumber") for n in names]!=[0,10001]:
                raise Blocked("GET part boundary inputs must be 0 and 10001")

    def resolve(self, obj, stack=None):
        if isinstance(obj,list):
            return [self.resolve(v,stack) for v in obj]
        if not isinstance(obj,dict):
            return obj
        if set(obj)=={"ref"}:
            return field(self.saved,obj["ref"])
        if set(obj)=={"file"}:
            source=upload(obj["file"])
            return stack.enter_context(source.open("rb")) if stack else source.read_bytes()
        if set(obj)=={"text_file"}:
            return upload(obj["text_file"]).read_text(encoding="utf-8")
        return {k:self.resolve(v,stack) for k,v in obj.items()}

    def signed_client(self, entry):
        from .s3_client import client_for
        profile = entry.get("profile")
        region = entry.get("region",self.ctx.region)
        key=(region,profile)
        if key not in self.clients:
            if profile:
                path=ROOT/"config/rest_profiles.local.json"
                if not path.exists():
                    raise Blocked(f"Set {region}.{profile} in config/rest_profiles.local.json")
                creds=json.loads(path.read_text(encoding="utf-8-sig")).get(region,{}).get(profile,{})
            else:
                creds=self.ctx.config["credentials"][region]
            if not all(creds.get(k) for k in ("accesskey","secret key")):
                raise Blocked(f"Set {region}.{profile} accesskey and secret key in config/rest_profiles.local.json" if profile else f"Set the regional keys for {region} in config/region_credentials.json")
            self.clients[key]=client_for(region,credentials=creds,config=self.ctx.config)
            self.ctx.attach_trace(self.clients[key])
        return self.clients[key]

    def dispatch(self, name, operation, negative=False, gate=None, validate=True):
        from botocore.exceptions import ClientError
        entry=self.data[name]
        expect=entry["expect"]
        if negative and (not expect.get("error") or not 400<=int(expect["status"])<500):
            raise Blocked(name+" needs the expected 4xx status and service error")
        with ExitStack() as stack:
            params=self.resolve(entry["params"],stack)
            client=self.signed_client(entry)
            if gate:
                gate.wait(timeout=15)
            try:
                response=getattr(client,operation)(**params)
                if "Payload" in response:  # Select errors can arrive after HTTP 200
                    with closing(response.pop("Payload")) as events:
                        chunks=[]
                        ended=False
                        for event in events:
                            if "Records" in event:
                                chunks.append(event["Records"]["Payload"])
                            ended |= "End" in event
                        response["RecordsSHA256"]=sha256(b"".join(chunks)).hexdigest()
                        response["Ended"]=ended
                if "Body" in response and hasattr(response["Body"],"read"):
                    with closing(response.pop("Body")) as stream:
                        digest=sha256()
                        for chunk in iter(lambda:stream.read(1024*1024),b""):
                            digest.update(chunk)
                    response["BodySHA256"]=digest.hexdigest()
            except ClientError as exc:
                response=exc.response
        self.saved[name]=response
        if validate:
            self.verify(name,response,negative)
            if not negative and response["ResponseMetadata"]["HTTPStatusCode"] >= 400:
                raise CheckFailed(self.ctx.code, name+" unexpectedly rejected")
        return response

    def verify(self,name,response,negative=False):
        exp=self.data[name]["expect"]
        status=response["ResponseMetadata"]["HTTPStatusCode"]
        err=response.get("Error",{})
        code=err.get("Code","")
        msg=err.get("Message") or HTTPStatus(status).phrase
        self.ctx.code=f"{status} {code}".strip()
        self.ctx.message=msg
        self.ctx.history.append(f"{name} {self.ctx.code}")
        if status!=exp["status"] or (negative and not code) or (exp.get("error") and code!=exp["error"]):
            expected = f"HTTP {exp['status']}" + (f" {exp['error']}" if exp.get("error") else "")
            raise CheckFailed(self.ctx.code,
                              f"{name}: expected {expected}, got HTTP {self.ctx.code}. Service message: {msg}")
        if exp.get("message") and exp["message"] not in msg:
            raise CheckFailed(self.ctx.code,
                              f"{name}: expected message containing {exp['message']!r}, got {msg!r}")
        for path,wanted in exp.get("equals",{}).items():
            self.ctx.equal(field(response,path),self.resolve(wanted),name+" response field "+path)
        if exp.get("file"):
            with upload(exp["file"]).open("rb") as source:
                digest=sha256()
                for chunk in iter(lambda:source.read(1024*1024),b""):
                    digest.update(chunk)
            self.ctx.equal(response.get("BodySHA256",response.get("RecordsSHA256")),digest.hexdigest(),name+" returned different bytes")

    def request(self,name,operation,negative=False):
        return self.dispatch(name,operation,negative)

    def parallel(self, a, op_a, b, op_b):
        self.signed_client(self.data[a])
        self.signed_client(self.data[b])
        gate=Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(self.dispatch,n,op,False,gate,False) for n,op in [(a,op_a),(b,op_b)]]
            responses=[j.result() for j in jobs]
        # Either concurrent caller can win. Check the complete multiset of outcomes.
        if self.ctx.case_id in ("TC070","TC071"):
            self.ctx.equal(sorted(r["ResponseMetadata"]["HTTPStatusCode"] for r in responses),[200,412],"Expected one committed write and one failed precondition")
        results=sorted(responses,key=lambda r:(r["ResponseMetadata"]["HTTPStatusCode"],r.get("Error",{}).get("Code","")))
        names=sorted((a,b),key=lambda n:(self.data[n]["expect"]["status"],self.data[n]["expect"].get("error","")))
        for name,response in zip(names,results):
            self.verify(name,response)

    def poll(self,name,operation):
        entry=self.data[name]
        timeout=float(entry["timeout_seconds"])
        interval=float(entry["interval_seconds"])
        if not 0<interval<=timeout:
            raise Blocked("Supply a positive polling interval and observation window")
        end=monotonic()+timeout
        while True:
            try:
                return self.dispatch(name,operation)
            except CheckFailed:
                if monotonic()>=end: raise
                sleep(min(interval,max(0,end-monotonic())))

    def http(self,name,method,observe=False):
        entry=self.data[name]
        params=self.resolve(entry["params"])
        if not params.get("url"):
            raise Blocked("Supply the target URL for "+name)
        req=Request(params["url"],headers=params.get("headers",{}),method=method)
        self.ctx.exchanges.append({"method":method,"url":safe_url(params["url"])})
        end=monotonic()+float(entry.get("timeout_seconds",0))
        while True:
            operation = OperationLog(self.ctx, f"HTTP {method}")
            try:
                reply=urlopen(req,timeout=30)
            except HTTPError as exc:
                reply=exc
            except Exception as exc:
                operation.finish(exception=exc)
                raise
            with closing(reply):
                self.ctx.exchanges.append({"status":reply.status})
                operation.finish(reply.status)
                body=reply.read()
                response={"ResponseMetadata":{"HTTPStatusCode":reply.status},
                          "Headers":{k.lower():v for k,v in reply.headers.items()},
                          "BodySHA256":sha256(body).hexdigest()}
                try:
                    self.verify(name,response)
                    for header in entry["expect"].get("absent_headers",[]):
                        self.ctx.equal(header.lower() in response["Headers"],False,"Unexpected "+header)
                    for fragment in entry["expect"].get("contains",[]):
                        self.ctx.equal(str(self.resolve(fragment)).encode() in body,True,name+" lacks expected record")
                    for fragment in entry["expect"].get("excludes",[]):
                        self.ctx.equal(str(self.resolve(fragment)).encode() in body,False,name+" contains unexpected record")
                    if observe and entry.get("observe_full_window"):
                        if monotonic() < end:
                            sleep(min(float(entry["interval_seconds"]), max(0,end-monotonic())))
                            continue
                    return response
                except CheckFailed:
                    if not observe or entry.get("observe_full_window") or monotonic()>=end: raise
                    sleep(min(float(entry.get("interval_seconds",5)),max(0,end-monotonic())))

    def wait(self,name):
        deadline=datetime.fromisoformat(self.data[name]["params"]["until"])
        if deadline.tzinfo is None:
            raise Blocked("Supply an expiry time including timezone")
        sleep(max(0,(deadline-datetime.now(timezone.utc)).total_seconds()))

    def invalid_sdk_request(self,name):
        from botocore.exceptions import ParamValidationError
        try:
            self.signed_client(self.data[name]).put_object(**self.data[name]["params"])
        except ParamValidationError as exc:
            self.ctx.equal("Key" in str(exc),True,"Expected missing Key validation")
            self.ctx.code="SDK_VALIDATION"
            self.ctx.message="SDK rejected missing Key before sending HTTP"
            return
        raise CheckFailed("SDK_VALIDATION","Expected SDK to reject request")

    def close(self):
        for client in self.clients.values():
            client.close()
