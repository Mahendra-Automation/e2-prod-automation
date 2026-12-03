"""Application logs scoped to one suite run."""
from contextlib import contextmanager
from datetime import datetime
from http import HTTPStatus
import logging
import re


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def safe_message(message, secrets=()):
    for secret in secrets:
        if secret:
            message = message.replace(secret, "[redacted]")
    message = re.sub(r"https?://[^\s?]+\?[^\s]+", "[URL query redacted]", message)
    return " ".join(message.split())[:750]


class OperationLog:
    def __init__(self, ctx, name, secrets=(), bucket=None):
        self.logger = getattr(ctx, "logger", None)
        self.label = f"{getattr(ctx, 'case_module', 'REST')} {ctx.case_id} region={ctx.region}"
        if isinstance(bucket, str) and bucket:
            bucket_text = bucket if re.fullmatch(r"[A-Za-z0-9._-]+", bucket) else repr(bucket)
            self.label += f" bucket={bucket_text}"
        self.operation = {
            "PutObject": "upload",
            "UploadPart": "upload part",
            "UploadPartCopy": "upload part copy",
            "CreateMultipartUpload": "start multipart upload",
            "CompleteMultipartUpload": "complete multipart upload",
        }.get(name, name)
        self.secrets = secrets

    def finish(self, status=None, message=None, error_code="", exception=None):
        if not self.logger:
            return
        if not message and status is not None:
            try:
                message = HTTPStatus(status).phrase
            except ValueError:
                message = "HTTP response"
        message = message or (type(exception).__name__ if exception else "No HTTP response")
        message = safe_message(message, self.secrets)
        self.logger.debug(
            "%s | %s | response code=%s | service code=%s | message=%s",
            self.label, self.operation,
            status if status is not None else "none", error_code or "-", message,
        )


@contextmanager
def run_logger(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.Logger("e2.run", level=logging.DEBUG)
    formatter = logging.Formatter(
        "%(levelname)-7s [%(filename)s:%(lineno)d] %(message)s"
    )
    file_handler = logging.FileHandler(path, encoding="utf-8")
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    for handler in (file_handler, console_handler):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    try:
        yield logger
    finally:
        for handler in (file_handler, console_handler):
            logger.removeHandler(handler)
            handler.close()
