"""Authorize the configured Gmail sender and deliver reports through the Gmail API."""
from base64 import urlsafe_b64encode
from email.policy import SMTP
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

SCOPES = (
    "https://www.googleapis.com/auth/gmail.send",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
)
CLIENT_PATH = Path("config/gmail_oauth_client.json")
TOKEN_PATH = Path("config/gmail_oauth_token.json")
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def authorize(root, sender, expected_client_id=None):
    client_path = root / CLIENT_PATH
    if not client_path.is_file():
        raise ValueError(f"Save the Google desktop OAuth client JSON at {client_path}.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import AuthorizedSession
    from google.auth.exceptions import GoogleAuthError
    from oauthlib.oauth2 import OAuth2Error
    from requests.exceptions import RequestException

    client = json.loads(client_path.read_text(encoding="utf-8-sig")).get("installed")
    if not isinstance(client, dict) or not all(client.get(key) for key in ("client_id", "client_secret")):
        raise ValueError("Gmail OAuth requires the downloaded Desktop app client JSON.")
    if expected_client_id and client["client_id"] != expected_client_id:
        raise ValueError("The OAuth client JSON does not match gmail_oauth_client_id in report_email.json.")
    flow = InstalledAppFlow.from_client_config({"installed": client}, SCOPES,
                                               autogenerate_code_verifier=True)
    try:
        credentials = flow.run_local_server(
            host="127.0.0.1", port=0, open_browser=False, timeout_seconds=180,
            authorization_prompt_message="Open this URL in your browser to authorize Gmail: {url}",
            success_message="Google returned to E2 Automation. Check the terminal for the result.",
            login_hint=sender, prompt="consent",
        )
        with AuthorizedSession(credentials) as session:
            response = session.get(USERINFO_URL, timeout=20)
            response.raise_for_status()
            identity = response.json()
    except (GoogleAuthError, OAuth2Error, RequestException, AttributeError, TimeoutError):
        raise ValueError("Gmail authorization did not complete. Check the Google consent screen and retry.") from None
    if not identity.get("email_verified") or identity.get("email", "").casefold() != sender.casefold():
        raise ValueError(f"Authorize the configured sender account {sender}.")
    if not credentials.refresh_token:
        raise ValueError("Google did not issue a refresh token. Run Gmail authorization again.")
    token = json.loads(credentials.to_json())
    token["sender_email"] = sender
    path = root / TOKEN_PATH
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            prefix=path.stem + "-", suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(token, stream)
        except Exception:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def send(root, message):
    token_path = root / TOKEN_PATH
    if not token_path.is_file():
        raise ValueError("Gmail OAuth authorization is required. Run main.py --authorize-gmail.")
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials
    from requests.exceptions import RequestException

    token = json.loads(token_path.read_text(encoding="utf-8"))
    sender = str(message["From"])
    if token.get("sender_email", "").casefold() != sender.casefold():
        raise ValueError("The Gmail OAuth token belongs to a different sender. Authorize Gmail again.")
    credentials = Credentials.from_authorized_user_info(token, SCOPES)
    body = {"raw": urlsafe_b64encode(message.as_bytes(policy=SMTP)).decode("ascii")}
    try:
        with AuthorizedSession(credentials) as session:
            response = session.post(SEND_URL, json=body, timeout=30)
    except GoogleAuthError:
        raise ValueError("Gmail OAuth token refresh failed. Run main.py --authorize-gmail again.") from None
    except RequestException:
        raise ValueError("Gmail API delivery could not be confirmed. Check Sent mail before retrying.") from None
    if not response.ok:
        raise ValueError(f"Gmail API rejected the report (HTTP {response.status_code}).")
    if not response.json().get("id"):
        raise ValueError("Gmail API did not return a message ID. Check Sent mail before retrying.")
