import os
import re
import time
import base64
import html
import json
from datetime import datetime, timezone
from email.utils import parseaddr

from playwright.sync_api import sync_playwright
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


ROOT = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(ROOT, "credentials.json")
TOKEN_FILE = os.path.join(ROOT, "token.json")
GMAIL_ACCOUNT = "navinder10000coders@gmail.com"

# Read-only access to the user's Gmail mailbox.
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def connect_gmail():
    """Authorize the user with Google OAuth and create a Gmail API client."""
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            "credentials.json is missing. Download OAuth Desktop credentials "
            "from Google Cloud Console and place the file beside automation.py."
        )

    def build_service(credentials):
        service = build("gmail", "v1", credentials=credentials)
        profile = service.users().getProfile(userId="me").execute()
        return service, profile.get("emailAddress", "")

    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

        if creds.expired and creds.refresh_token:
            creds.refresh(Request())

        if creds.valid:
            _, authorized_account = build_service(creds)
            if authorized_account.lower() != GMAIL_ACCOUNT.lower():
                print(
                    "Cached Gmail authorization belongs to "
                    f"{authorized_account or 'an unknown account'}; reauthorizing."
                )
                os.remove(TOKEN_FILE)
                creds = None

    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(
            CREDENTIALS_FILE, SCOPES
        )
        creds = flow.run_local_server(port=0, login_hint=GMAIL_ACCOUNT)

        service, authorized_account = build_service(creds)
        if authorized_account.lower() != GMAIL_ACCOUNT.lower():
            raise PermissionError(
                f"Authorized Gmail account is {authorized_account or 'unknown'}; "
                f"expected {GMAIL_ACCOUNT}. "
                "Choose the expected account in Google's sign-in window."
            )

        token_data = json.loads(creds.to_json())
        token_data["account"] = authorized_account
        with open(TOKEN_FILE, "w", encoding="utf-8") as token_file:
            json.dump(token_data, token_file)

        return service

    service, authorized_account = build_service(creds)
    if authorized_account.lower() != GMAIL_ACCOUNT.lower():
        raise PermissionError(
            f"Authorized Gmail account is {authorized_account or 'unknown'}; "
            f"expected {GMAIL_ACCOUNT}."
        )

    token_data = json.loads(creds.to_json())
    token_data["account"] = authorized_account
    with open(TOKEN_FILE, "w", encoding="utf-8") as token_file:
        json.dump(token_data, token_file)

    return service


def _decode_gmail_data(data):
    """Decode Gmail's URL-safe base64 message body."""
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    raw = base64.urlsafe_b64decode(padded)
    return raw.decode("utf-8", errors="replace")


def get_email_body(payload):
    """Collect plain-text and HTML body parts from a Gmail message."""
    pieces = []

    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data")

    if body_data and mime_type in ("text/plain", "text/html"):
        pieces.append(_decode_gmail_data(body_data))

    for part in payload.get("parts", []) or []:
        pieces.append(get_email_body(part))

    return "\n".join(pieces)


def extract_otp(message_text, otp_regex=None):
    """
    Extract a 4-8 digit code only when it appears near an OTP-related phrase.
    Configure otp_regex per sender if that sender uses a different format.
    """
    text = html.unescape(message_text or "")
    text = re.sub(r"<[^>]*>", " ", text)
    text = re.sub(r"\s+", " ", text)

    if otp_regex:
        match = re.search(otp_regex, text, re.IGNORECASE)
        return match.group(1) if match else None

    patterns = [
        r"(?:otp|one[- ]time password|verification code|security code|login code)"
        r"[^0-9]{0,60}(\d{4,8})",
        r"(\d{4,8})[^A-Za-z]{0,30}(?:is your|as your)\s*"
        r"(?:otp|verification code|security code)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)

    return None


def _get_header(payload, header_name):
    for header in payload.get("headers", []) or []:
        if header.get("name", "").lower() == header_name.lower():
            return header.get("value", "")
    return ""


def get_latest_otp(
    service,
    request_started_epoch,
    sender=None,
    subject=None,
    otp_regex=None,
    timeout_seconds=150,
    poll_interval=5,
):
    """
    Poll Gmail for a message received after request_started_epoch.
    sender should be an exact sender email address when known.
    """
    query = f"after:{request_started_epoch}"
    if sender:
        query += f" from:{sender}"
    if subject:
        # Gmail query syntax; keep subject words simple in company config.
        query += f" subject:({subject})"

    print("Waiting for a new matching Gmail verification email...")
    deadline = time.time() + timeout_seconds
    seen_ids = set()

    while time.time() < deadline:
        response = service.users().messages().list(
            userId="me",
            q=query,
            maxResults=20
        ).execute()

        messages = response.get("messages", []) or []

        # Gmail list results are generally newest first.
        for item in messages:
            message_id = item["id"]
            if message_id in seen_ids:
                continue
            seen_ids.add(message_id)

            message = service.users().messages().get(
                userId="me",
                id=message_id,
                format="full"
            ).execute()

            received_ms = int(message.get("internalDate", "0"))
            if received_ms < request_started_epoch * 1000:
                continue

            payload = message.get("payload", {})
            from_header = _get_header(payload, "From")
            subject_header = _get_header(payload, "Subject")
            body = get_email_body(payload)

            # Print metadata only; never print the OTP or full email.
            print("Checking email from:", parseaddr(from_header)[1])
            print("Email subject:", subject_header)

            otp = extract_otp(body, otp_regex=otp_regex)
            if otp:
                print("A fresh verification code was found.")
                return otp

        time.sleep(poll_interval)

    raise TimeoutError(
        "No matching OTP email arrived before the timeout. "
        "Check the sender/subject filters and whether the site sends OTP by email."
    )


def fill_otp(page, otp, otp_selector=None, submit_selector=None):
    """
    Fill an OTP field using a company-specific selector where configured.
    If the site uses separate digit boxes, configure a selector matching all boxes.
    """
    selectors = []
    if otp_selector:
        selectors.append(otp_selector)

    selectors.extend([
        'input[autocomplete="one-time-code"]',
        'input[name*="otp" i]',
        'input[id*="otp" i]',
        'input[placeholder*="otp" i]',
        'input[aria-label*="otp" i]',
    ])

    for selector in selectors:
        try:
            locator = page.locator(selector)
            count = locator.count()

            if count == 1 and locator.first.is_visible():
                locator.first.fill(otp)
                if submit_selector:
                    page.locator(submit_selector).click()
                else:
                    # Enter is a common OTP form submission behavior, but
                    # some sites require a visible Verify/Continue button.
                    locator.first.press("Enter")
                return True

            if count == len(otp) and count > 1:
                for index, digit in enumerate(otp):
                    field = locator.nth(index)
                    if field.is_visible():
                        field.fill(digit)

                if submit_selector:
                    page.locator(submit_selector).click()
                return True

        except Exception:
            continue

    return False


def run_company(company, gmail_service, root=ROOT):
    name = company["name"]
    company_dir = os.path.join(root, name)
    screenshot_dir = os.path.join(company_dir, "screenshots")
    profile_dir = os.path.join(company_dir, "browser_profile")

    os.makedirs(screenshot_dir, exist_ok=True)
    os.makedirs(profile_dir, exist_ok=True)

    print("\n" + "=" * 60)
    print("STARTING:", name)
    print("=" * 60)

    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                channel="chrome",
                headless=False,
                no_viewport=True,
                args=["--start-maximized"],
            )

            try:
                page = context.pages[0] if context.pages else context.new_page()
                try:
                    page.goto(
                        company["homepage"],
                        wait_until="domcontentloaded",
                        timeout=60000
                    )
                except Exception as navigation_exc:
                    print(f"Homepage navigation failed: {navigation_exc}")
                page.wait_for_timeout(2500)

                print("Screenshot directory:", os.path.abspath(screenshot_dir))
                try:
                    print("Homepage title:", page.title())
                    print("Homepage URL:", page.url)
                except Exception as page_info_exc:
                    print(f"Could not read homepage details: {page_info_exc}")

                homepage_screenshot = os.path.abspath(
                    os.path.join(screenshot_dir, "homepage.png")
                )
                try:
                    page.screenshot(
                        path=homepage_screenshot,
                        full_page=True,
                        timeout=60000,
                    )
                except Exception as screenshot_exc:
                    print(f"Homepage full-page screenshot failed: {screenshot_exc}")
                    try:
                        page.screenshot(
                            path=homepage_screenshot,
                            full_page=False,
                            timeout=30000,
                        )
                    except Exception as fallback_exc:
                        print(f"Homepage screenshot fallback failed: {fallback_exc}")

                if os.path.isfile(homepage_screenshot) and os.path.getsize(homepage_screenshot) > 0:
                    print("Homepage screenshot saved:", homepage_screenshot)
                else:
                    print("Homepage screenshot was not created:", homepage_screenshot)

                # If already logged in, user can simply confirm and continue.
                print("\nLOGIN / OTP")
                print("In Chrome, open the site's login flow and request an email OTP.")
                print("If the existing browser profile is already signed in, no new OTP may be needed.")

                request_started = int(datetime.now(timezone.utc).timestamp())
                input(
                    "After entering your email/mobile and requesting the OTP "
                    "(or confirming an existing login), press ENTER here..."
                )

                # A saved session may already be logged in. User confirmation is
                # retained because login state differs across companies.
                use_gmail_otp = input(
                    "Did this login attempt send an OTP to this Gmail account? [y/N]: "
                ).strip().lower()

                if use_gmail_otp == "y":
                    try:
                        otp = get_latest_otp(
                            service=gmail_service,
                            request_started_epoch=request_started,
                            sender=company.get("otp_sender"),
                            subject=company.get("otp_subject"),
                            otp_regex=company.get("otp_regex"),
                            timeout_seconds=company.get("otp_timeout", 150),
                        )

                        filled = fill_otp(
                            page,
                            otp,
                            otp_selector=company.get("otp_selector"),
                            submit_selector=company.get("submit_selector"),
                        )

                        # Do not print or persist OTP.
                        del otp

                        if not filled:
                            print("Could not identify the OTP field automatically.")
                            input("Enter the code in Chrome and finish verification, then press ENTER...")
                        else:
                            page.wait_for_timeout(4000)
                    except TimeoutError as otp_exc:
                        print(f"Gmail OTP lookup failed: {otp_exc}")
                        input(
                            "Complete verification manually in Chrome, "
                            "then press ENTER..."
                        )
                else:
                    input(
                        "Complete login/verification manually in Chrome, "
                        "or confirm the saved session is active. Press ENTER to continue..."
                    )

                while True:
                    login_complete = input(
                        "Is login complete and the account/session ready? [y/N]: "
                    ).strip().lower()
                    if login_complete == "y":
                        break
                    input(
                        "Complete login in Chrome, including any additional "
                         "verification, then press ENTER..."
                    )

                successful_pages = 0
                search_items = list(company.get("search_items") or [])
                padding_items = [
                    "laptops", "mobiles", "headphones", "smart watches",
                    "keyboards", "gaming mouse", "monitors", "tablets",
                    "cameras", "bluetooth speakers",
                ]
                for padding_item in padding_items:
                    if len(search_items) >= 10:
                        break
                    if padding_item not in search_items:
                        search_items.append(padding_item)

                for index, item in enumerate(search_items, start=1):
                    if index > 10:
                        break
                    url = company["search_url"].format(query=item.replace(" ", "+"))

                    print(f"\n[{name}] Page {index}/10: {item}")

                    try:
                        page.goto(
                            url,
                            wait_until="domcontentloaded",
                            timeout=60000
                        )
                        page.wait_for_timeout(2500)
                    except Exception as exc:
                        print(f"Page {index} failed: {exc}")

                    try:
                        print("Title:", page.title())
                        print("URL:", page.url)
                    except Exception as page_info_exc:
                        print(f"Could not read search page details: {page_info_exc}")

                    screenshot_path = os.path.abspath(
                        os.path.join(screenshot_dir, f"page_{index:02d}.png")
                    )
                    os.makedirs(os.path.dirname(screenshot_path), exist_ok=True)

                    try:
                        page.screenshot(
                            path=screenshot_path,
                            full_page=True,
                            timeout=60000,
                        )
                    except Exception as screenshot_exc:
                        print(f"Full-page screenshot failed: {screenshot_exc}")
                        try:
                            page.screenshot(
                                path=screenshot_path,
                                full_page=False,
                                timeout=30000,
                            )
                        except Exception as fallback_exc:
                            print(f"Screenshot fallback failed: {fallback_exc}")

                    if os.path.isfile(screenshot_path) and os.path.getsize(screenshot_path) > 0:
                        print("Screenshot saved:", screenshot_path)
                        successful_pages += 1
                    else:
                        print("Screenshot was not created:", screenshot_path)

                    time.sleep(2)

                print(f"\n{name}: {successful_pages}/10 pages captured.")
                print("Screenshots directory:", os.path.abspath(screenshot_dir))

            except Exception as exc:
                print(f"\n{name} automation error: {exc}")
            finally:
                try:
                    context.close()
                except Exception as close_exc:
                    print(f"Could not close browser context cleanly: {close_exc}")
                print("Browser session closed:", name)
    except Exception as exc:
        print(f"\n{name} automation error: {exc}")
