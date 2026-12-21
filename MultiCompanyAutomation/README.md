# MultiCompanyAutomation

Starter project for authorized browser testing with Python, Playwright, Chrome,
and Gmail API read-only access.

## Included companies
- Amazon India
- Flipkart
- Myntra
- Meesho
- AJIO

Each company has its own:
- `screenshots/` folder
- `browser_profile/` folder (persistent Chrome profile)

## Setup

1. Install Python 3.10+.
2. Install Google Chrome.
3. In Google Cloud Console, create a project and enable Gmail API.
4. Configure OAuth consent / test user as needed.
5. Create an OAuth Client ID with application type **Desktop app**.
6. Download the JSON file and place it beside `automation.py` as `credentials.json`.
7. Install dependencies:

   ```bash
   pip install -r requirements.txt
   playwright install
   ```

8. Run:

   ```bash
   python run_all.py
   ```

The first run opens Google's OAuth authorization flow. Authorize your own Gmail
account. A local `token.json` is created for subsequent read-only Gmail access.

## OTP flow and important limitations

- The script does not request an OTP automatically. Open the site's login flow,
  enter your own email/mobile number, and request the OTP yourself.
- The script polls Gmail for a message received after the request timestamp.
- It only extracts codes that appear near common OTP/verification phrases.
- Set `otp_sender`, `otp_subject`, `otp_regex`, `otp_selector`, and
  `submit_selector` per company after inspecting a real verification email and
  the site's own login form.
- If the site sends OTP only by SMS, Gmail cannot read it.
- Some sites use CAPTCHA, risk checks, device verification, or login methods
  that cannot be automated by this generic starter. Complete those steps
  yourself. Do not bypass security checks.
- The script asks you to confirm login before it visits the search pages.
- Search URL formats and page availability can change; this is not a guarantee
  that all ten URLs will work on every site.

## Security

- Never share `credentials.json`, `token.json`, or any `browser_profile/`.
- Do not commit them to GitHub.
- Gmail access uses `gmail.readonly`; it does not send, delete, or modify email.
- OTP values are not printed or saved by the script.
- Use only your own accounts and follow each website's terms.

## Run one company

Each company folder includes a `run.py` convenience launcher. For example:

```bash
cd Flipkart
python run.py
```

To run all companies, use `python run_all.py` from the project root.
