"""Shared case results and optional SMTP delivery."""
from collections import Counter
from collections.abc import Mapping
import csv
import io
import json
import os
import smtplib
import ssl
from email.message import EmailMessage
from html import escape
from pathlib import Path
from time import perf_counter
from traceback import extract_tb
from datetime import datetime
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
UPLOADS = ROOT / "test_data/uploads"

class Blocked(Exception):
    pass

class CheckFailed(Exception):
    def __init__(self, code, message):
        self.code = str(code)
        super().__init__(message)

def upload(name):
    path = (UPLOADS / name).resolve()
    if not path.is_relative_to(UPLOADS.resolve()) or not path.is_file():
        raise Blocked(f"Supply test_data/uploads/{name}")
    return path

def measure(fn, ctx, logger=None):
    started = perf_counter()
    row = dict(tc_id=fn.tc_id, case_summary=fn.__doc__, region=ctx.region,
               result="PASS", code="", message="", duration_seconds=0)
    try:
        if hasattr(ctx, "region") and ctx.region is None:
            raise Blocked("No regional credentials configured")
        fn(ctx)
        row.update(code=", ".join(getattr(ctx, "history", [])) or ctx.code, message=ctx.message or "Expected responses and assertions matched")
    except Blocked as exc:
        row.update(result="BLOCKED", code="INPUT_REQUIRED", message=str(exc))
        if logger:
            logger.debug("%s case requirements not met. See CSV message for details.", fn.tc_id)
    except Exception as exc:
        response = getattr(exc, "response", None)
        if not isinstance(response, Mapping):
            response = {}
        error = response.get("Error", {})
        status = response.get("ResponseMetadata", {}).get("HTTPStatusCode", "")
        row.update(result="FAIL", code=getattr(exc, "code", None) or
                   " ".join(str(x) for x in (status, error.get("Code")) if x) or type(exc).__name__,
                   message=error.get("Message") or str(exc))
        if logger:
            locations = " -> ".join(
                f"{Path(frame.filename).name}:{frame.lineno} ({frame.name})"
                for frame in extract_tb(exc.__traceback__)
            )
            logger.debug("%s %s raised at %s", fn.tc_id, type(exc).__name__, locations)
    finally:
        row["duration_seconds"] = round(perf_counter() - started, 4)
    return row

CASE_COLUMNS = (
    ("tc_id", "Case ID"),
    ("duration_seconds", "Duration (s)"),
    ("case_summary", "Case summary"),
    ("result", "Result"),
)
FAILURE_COLUMN = ("failure_reason", "Failure reason")
CSV_FIELDS = [field for field, _ in CASE_COLUMNS] + ["region", FAILURE_COLUMN[0]]


def _group_report_rows(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["region"] or "Unconfigured", []).append(row)
    return groups


def result_tables(rows):
    groups = _group_report_rows(rows)
    text, html = [], []
    for region, cases in groups.items():
        counts = Counter(case["result"] for case in cases)
        summary = f"{len(cases)} cases | {counts['PASS']} passed | {counts['FAIL']} failed | {counts['BLOCKED']} blocked"
        columns = CASE_COLUMNS + ((FAILURE_COLUMN,) if counts["FAIL"] else ())
        text.extend((region, summary, " | ".join(label for _, label in columns)))
        html.extend((f"<h2>{escape(region)}</h2><p>{escape(summary)}</p>",
                     "<table border='1' cellpadding='6' cellspacing='0'><thead><tr>",
                     "".join(f"<th scope='col'>{escape(label)}</th>" for _, label in columns),
                     "</tr></thead><tbody>"))
        for case in cases:
            values = [case.get(field) for field, _ in columns]
            values = ["" if value is None else str(value) for value in values]
            text.append(" | ".join(" ".join(value.split()) for value in values))
            html.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in values) + "</tr>")
        text.append("")
        html.append("</tbody></table>")
    return "\n".join(text), "\n".join(html)


def failure_reason(row):
    if row["result"] != "FAIL":
        return ""
    return row.get("failure_reason") or row.get("message") or row.get("code") or ""


def report(rows, run_id=None):
    run_id = run_id or datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8]
    path = ROOT / "reports/consolidated" / f"{run_id}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [dict({field: row.get(field) for field in CSV_FIELDS},
                 failure_reason=failure_reason(row)) for row in rows]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    html_path = path.with_suffix(".html")
    _, tables = result_tables(rows)
    title = f"E2 automation results | {escape(run_id)}"
    html_path.write_text(
        "<!doctype html><html lang='en'><meta charset='utf-8'>"
        f"<title>{title}</title><style>"
        "body{font-family:system-ui,sans-serif;margin:2rem;color:#172534}"
        "table{border-collapse:collapse;width:100%;max-width:110rem}"
        "th,td{text-align:left;vertical-align:top;border:1px solid #c2ccd6}"
        "th{background:#edf3f8}td:nth-child(2){white-space:nowrap}"
        "h2{margin-top:2rem}td:last-child{overflow-wrap:anywhere}"
        f"</style><h1>{title}</h1>{tables}</html>", encoding="utf-8",
    )
    print(html_path)
    print(path)
    return path


def build_report_email(rows, sender, recipients):
    """Build the plain-text and HTML versions of a results email."""
    groups = _group_report_rows(rows)
    overall = Counter(row["result"] for row in rows)
    intro = "Please find the below e2 suite automation results."
    heading_color = "#17455d"
    status_colors = {"PASS": "#16713d", "FAIL": "#b42318", "BLOCKED": "#845400"}
    totals_columns = (("total", "Total run cases"), ("pass", "Pass"), ("fail", "Fail"))
    detail_columns = CASE_COLUMNS + (FAILURE_COLUMN,)

    text = [intro, ""]
    html = [
        "<style>"
        ".e2-report td{padding:7px 10px;border:1px solid #d8e3e9;vertical-align:top}"
        ".e2-report tbody tr:nth-child(even){background:#f3f8fa}"
        ".e2-report td:last-child{overflow-wrap:anywhere}"
        "</style>",
        '<div class="e2-report" style="font:14px Arial,sans-serif;color:#172534;max-width:1000px">',
        f"<p>{escape(intro)}</p>",
    ]

    def heading(label):
        text.append(label)
        html.append(f'<h2 style="color:{heading_color};font-size:19px;margin:24px 0 8px"><strong>{escape(label)}</strong></h2>')

    def table(columns, entries):
        text.append(" | ".join(label for _, label in columns))
        html.append(
            '<table cellpadding="7" cellspacing="0" border="1" bordercolor="#d8e3e9" '
            'style="width:100%;border-collapse:collapse;margin-bottom:18px;text-align:left">'
            '<thead><tr>'
        )
        for _, label in columns:
            html.append(
                f'<th scope="col" bgcolor="{heading_color}" '
                f'style="background:{heading_color};color:#fff;padding:9px 10px">{escape(label)}</th>'
            )
        html.append("</tr></thead><tbody>")
        for entry in entries:
            cells, rendered = [], []
            for field, _ in columns:
                value = entry.get(field)
                value = "" if value is None else str(value)
                cells.append(" ".join(value.split()))
                color_key = value if field == "result" else field.upper()
                color = status_colors.get(color_key)
                style = f' style="color:{color};font-weight:bold"' if color else ""
                rendered.append(f"<td{style}>{escape(value)}</td>")
            text.append(" | ".join(cells))
            html.append("<tr>" + "".join(rendered) + "</tr>")
        text.append("")
        html.append("</tbody></table>")

    heading("Overall results")
    table(totals_columns, [{"total": len(rows), "pass": overall["PASS"], "fail": overall["FAIL"]}])
    if overall["BLOCKED"]:
        blocked = f"{overall['BLOCKED']} cases blocked."
        text.extend((blocked, ""))
        html.append(f"<p>{escape(blocked)}</p>")

    heading("Results by region")
    regional_totals = []
    for region, cases in groups.items():
        counts = Counter(case["result"] for case in cases)
        regional_totals.append({
            "region": region, "total": len(cases), "pass": counts["PASS"], "fail": counts["FAIL"],
        })
    table((("region", "Region"), ("total", "Total cases run"), *totals_columns[1:]), regional_totals)

    for region, cases in groups.items():
        heading(region)
        table(detail_columns, (dict(case, failure_reason=failure_reason(case)) for case in cases))
    html.append("</div>")

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = f"E2 automation results - {datetime.now():%d-%m-%Y}"
    msg.set_content("\n".join(text))
    msg.add_alternative("\n".join(html), subtype="html")
    return msg


def send_report(path, *, automatic=False):
    """Send a saved consolidated report. Return False when automatic email is disabled."""
    config = ROOT / "config/report_email.json"
    if automatic and not config.exists():
        return False
    settings = json.loads(config.read_text(encoding="utf-8-sig"))
    if automatic and not settings.get("enabled", False):
        return False
    if not all(settings.get(key) for key in ("sender", "recipients")):
        raise ValueError("Set sender and recipients in config/report_email.json.")

    reader = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"), newline=""))
    rows = list(reader)
    if not rows or not {"region", "result"}.issubset(reader.fieldnames or []):
        raise ValueError("Expected a completed consolidated results CSV.")
    msg = build_report_email(rows, settings["sender"], settings["recipients"])
    transport = settings.get("transport", "smtp")
    if transport == "gmail_oauth":
        from gmail_oauth import send
        send(ROOT, msg)
    elif transport == "microsoft_graph":
        from microsoft_graph_mail import send
        send(ROOT, settings, msg)
    elif transport == "smtp":
        _send_smtp(settings, msg)
    else:
        raise ValueError(f"Unknown report email transport {transport!r}.")
    return True


def _send_smtp(settings, msg):
    from dotenv import load_dotenv

    if not all(settings.get(key) for key in ("host", "port")):
        raise ValueError("Set SMTP host and port in config/report_email.json.")
    load_dotenv(ROOT / ".env")
    username = settings.get("username")
    password = os.getenv("E2_SMTP_PASSWORD")
    if username and not password:
        raise ValueError("Set E2_SMTP_PASSWORD in the local .env file.")
    with smtplib.SMTP(settings["host"], settings["port"], timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if username:
            smtp.login(username, password)
        refused = smtp.send_message(msg)
        if refused:
            raise ValueError("SMTP refused delivery to: " + ", ".join(refused))
