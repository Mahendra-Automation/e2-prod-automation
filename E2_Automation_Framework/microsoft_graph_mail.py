"""Submit an E2 results message to Microsoft Graph using certificate authentication."""
from base64 import b64encode
from email.policy import SMTP
import re
from urllib.parse import quote
from uuid import UUID


def _format_report_details_for_outlook(message):
    """Keep case-table columns equal when Outlook lays out the HTML body."""
    part = message.get_body(preferencelist=("html",))
    if part is None:
        return

    def format_table(match):
        opening, header, rows, closing = match.groups()
        if "Failure reason</th>" not in header:
            return match[0]
        opening = opening.replace('style="', 'style="table-layout:fixed;', 1)
        header = header.replace('<th ', '<th width="20%" ')
        rows = re.sub(
            r"<td>([^<]+)</td></tr>",
            lambda reason: (
                '<td style="word-wrap:break-word;overflow-wrap:anywhere;word-break:break-word;'
                'vertical-align:top;color:#465b67;font-size:13px;line-height:1.4">'
                + reason[1].replace(" | ", "<br>").replace(". Service message:", ".<br>Service message:")
                + "</td></tr>"
            ),
            rows,
        )
        rows = re.sub(r"<td(?=[ >])", '<td width="20%"', rows)
        return opening + header + rows + closing

    html = part.get_content()
    formatted = re.sub(
        r"(<table\b[^>]*>)(<thead>.*?</thead><tbody>)(.*?)(</tbody></table>)",
        format_table,
        html,
        flags=re.DOTALL,
    )
    if formatted != html:
        part.set_content(formatted, subtype="html")


def send(root, settings, message):
    import msal
    import requests

    try:
        tenant = str(UUID(settings["graph_tenant_id"]))
        app_id = str(UUID(settings["graph_client_id"]))
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ValueError("Set valid graph_tenant_id and graph_client_id in config/report_email.json.") from None

    certificate = root / "config/microsoft_graph_client.pfx"
    if not certificate.is_file():
        raise ValueError("Microsoft Graph requires the local certificate key at config/microsoft_graph_client.pfx.")

    try:
        app = msal.ConfidentialClientApplication(
            app_id,
            authority=f"https://login.microsoftonline.com/{tenant}",
            client_credential={"private_key_pfx_path": str(certificate)},
            timeout=20,
        )
        token_result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    except requests.RequestException:
        raise ValueError("Could not contact Microsoft Entra to authorize report email.") from None

    token = token_result.get("access_token")
    if not token:
        codes = ", ".join(str(code) for code in token_result.get("error_codes", []))
        suffix = f" (Entra error {codes})" if codes else ""
        raise ValueError(f"Microsoft Entra denied report email authorization{suffix}.")

    mailbox = quote(settings["sender"], safe="")
    endpoint = f"https://graph.microsoft.com/v1.0/users/{mailbox}/sendMail"
    _format_report_details_for_outlook(message)
    try:
        response = requests.post(
            endpoint,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
            data=b64encode(message.as_bytes(policy=SMTP)),
            timeout=30,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise ValueError("Microsoft Graph delivery could not be confirmed. Check Sent Items before retrying.") from None
    if response.status_code != 202:
        request_id = response.headers.get("request-id")
        suffix = f" (request ID {request_id})" if request_id else ""
        hint = " Verify the mailbox-scoped Application Mail.Send grant." if response.status_code == 403 else ""
        raise ValueError(f"Microsoft Graph rejected the report with HTTP {response.status_code}{suffix}.{hint}")
