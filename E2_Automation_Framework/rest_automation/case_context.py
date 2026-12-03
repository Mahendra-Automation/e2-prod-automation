from contextlib import contextmanager, closing
from sys import exc_info
from uuid import uuid4
from .bucket_names import new_bucket_name
from run_logging import OperationLog, safe_message
import json
from case_runtime import ROOT, upload, Blocked, CheckFailed

class RestContext:
    def __init__(self, region, case_id, config, inputs):
        self.region, self.case_id, self.config = region, case_id, config
        self.inputs = inputs.get(case_id, {})
        self.code, self.message = "", ""
        self.history = []
        self._client = None
        self.exchanges = []
        self.log_secrets = set()

    def required(self, key):
        if not self.inputs.get(key):
            raise Blocked(f"Supply {self.case_id}.{key} in testdata/rest_cases.json")
        return self.inputs[key]

    def setting(self, key):
        value = self.inputs.get(key, self.config.get("case_environment", {}).get(self.region, {}).get(key))
        if value is None or value == "":
            raise Blocked(f"{self.case_id}: set {self.region}.{key} in config/rest_environment.local.json or {self.case_id}.{key} in testdata/rest_cases.json")
        return value

    @contextmanager
    def restricted_client(self, default_profile):
        """Call with a configured test identity while keeping fixture setup on the owner."""
        from .requests import Requests

        profile = self.inputs.get("profile", default_profile)
        with Requests(self) as clients:
            restricted = clients.signed_client({"profile": profile})
            @contextmanager
            def use():
                original = self._client
                self._client = restricted
                try:
                    yield
                finally:
                    self._client = original
            yield use

    @property
    def client(self):
        if self.region is None:
            raise Blocked("Supply regional credentials in config/region_credentials.json")
        from .s3_client import client_for
        if self._client is None:
            self._client = client_for(self.region,config=self.config)
            self.attach_trace(self._client)
        return self._client

    def attach_trace(self,client):
        from threading import local
        from urllib.parse import urlsplit
        active = local()
        credentials = client._request_signer._credentials
        secrets = (credentials.access_key, credentials.secret_key, credentials.token)
        self.log_secrets.update(secret for secret in secrets if secret)

        def capture_target(params, context, **kwargs):
            active.bucket = params.get("Bucket")

        def sent(request, **kwargs):
            parts=urlsplit(request.url)
            bucket = getattr(active, "bucket", None)
            event = {"method": request.method, "url": parts.scheme + "://" + parts.netloc + parts.path}
            if isinstance(bucket, str) and bucket:
                event["bucket"] = bucket
            self.exchanges.append(event)
            if not getattr(active, "operation", None):
                operation = kwargs["event_name"].rsplit(".", 1)[-1]
                active.operation = OperationLog(self, operation, secrets, bucket=bucket)

        def received(http_response, model, parsed, **kwargs):
            detail = parsed.get("Error", {})
            self.exchanges.append({"operation":model.name,"status":http_response.status_code,
                                   "error":detail.get("Code",""), "message":safe_message(detail.get("Message",""), self.log_secrets)})
            finish(http_response.status_code, detail.get("Message"), detail.get("Code", ""))

        def finish(status=None, message=None, error_code="", exception=None):
            operation = getattr(active, "operation", None)
            if operation:
                active.operation = None
                operation.finish(status, message, error_code, exception)

        def failed(exception, **kwargs):
            finish(exception=exception)

        client.meta.events.register("before-parameter-build.s3", capture_target)
        client.meta.events.register("before-send.s3",sent)
        client.meta.events.register("after-call.s3",received)
        client.meta.events.register("after-call-error.s3",failed)

    def call(self, operation, params, status=200, error=None, message=None, *, client=None):
        client = self.client if client is None else client
        from botocore.exceptions import ClientError
        try:
            response = getattr(client, operation)(**params)
        except ClientError as exc:
            response = exc.response
        actual = response["ResponseMetadata"]["HTTPStatusCode"]
        detail = response.get("Error", {})
        self.code = str(actual) + (" " + detail["Code"] if detail.get("Code") else "")
        from http import HTTPStatus
        self.message = detail.get("Message") or HTTPStatus(actual).phrase
        if actual != status or (error is not None and detail.get("Code") != error) or (message and message not in self.message):
            stream = response.get("Body") or response.get("Payload")
            if hasattr(stream, "close"):
                stream.close()
            target = f" bucket={params['Bucket']!r}" if "Bucket" in params else ""
            wildcard = " with If-Match: *" if params.get("IfMatch") == "*" else ""
            expected = f"HTTP {status}" + (f" {error}" if error else "")
            if message is not None:
                expected += f" and message containing {message!r}"
            raise CheckFailed(
                self.code,
                f"{operation}{wildcard}{target}: expected {expected}, got HTTP {self.code}. Service message: {self.message}",
            )
        self.history.append(self.code)
        return response

    def equal(self, actual, expected, label):
        if actual != expected:
            def describe(value):
                if isinstance(value, bytes):
                    return f"{len(value)} bytes"
                return repr(value)[:200]
            raise CheckFailed(self.code or "ASSERTION",
                              f"{label}: expected {describe(expected)}, got {describe(actual)}")

    @contextmanager
    def bucket(self, **options):
        if self.region is None:
            raise Blocked("Supply regional credentials")
        name = new_bucket_name(self.config["region_codes"][self.region])
        self.call("create_bucket", dict(options, Bucket=name))
        yield name

    @contextmanager
    def object(self, bucket, filename="upload_primary.bin", key=None, **kwargs):
        key = key or "case/" + uuid4().hex
        params = {"Bucket":bucket,"Key":key}
        with upload(filename).open("rb") as body:
            reply = self.call("put_object", dict(params, Body=body, **kwargs))
        try:
            yield params, reply
        finally:
            case_error = exc_info()[1]
            try:
                self.call("delete_object", params, 204)
            except Exception as cleanup_error:
                if case_error is None:
                    raise
                logger = getattr(self, "logger", None)
                if logger:
                    logger.error("%s | object cleanup failed after case failure | %s",
                                 self.case_id, safe_message(str(cleanup_error), self.log_secrets))

    def compare_file(self, params, filename):
        response = self.call("get_object", params)
        with closing(response["Body"]) as body, upload(filename).open("rb") as src:
            while True:
                chunk = src.read(1024 * 1024)
                self.equal(body.read(len(chunk) or 1), chunk, "Downloaded bytes differ from " + filename)
                if not chunk:
                    break

