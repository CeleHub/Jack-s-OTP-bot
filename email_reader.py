import imaplib
import email
import re

SERVICE_SENDERS = {
    "netflix":     "info@account.netflix.com",
    "disney":      "disneyplus.com",
    "crunchyroll": "crunchyroll.com",
    "primevideo":  "amazon.com",
}

OTP_PATTERNS = {
    "netflix":     r'\b\d{4,6}\b',
    "disney":      r'(\d{6})',
    "crunchyroll": r'(\d{6})',
    "primevideo":  r'(\d{6})',
}


import datetime

def fetch_otp(email_addr, app_password, imap_server, service="netflix"):
    service       = service.lower()
    sender_domain = SERVICE_SENDERS.get(service, "netflix.com")
    otp_pattern   = OTP_PATTERNS.get(service, r'\b\d{4,6}\b')

    try:
        mail = imaplib.IMAP4_SSL(imap_server)
        mail.login(email_addr, app_password)
        mail.select("inbox")

        # Search for messages from the last 1 day to be safe, then filter by time in Python
        date = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%d-%b-%Y")
        _, data = mail.search(None, f'(SINCE "{date}" FROM "{sender_domain}")')
        ids = data[0].split()

        if not ids:
            mail.logout()
            return None

        now = datetime.datetime.now(datetime.timezone.utc)
        ten_minutes_ago = now - datetime.timedelta(minutes=10)

        for num in reversed(ids):
            _, msg_data = mail.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])

            # Check if the email is recent (last 10 minutes)
            date_str = msg.get("Date")
            if date_str:
                msg_date = email.utils.parsedate_to_datetime(date_str)
                if msg_date < ten_minutes_ago:
                    continue

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            otp_match = re.search(otp_pattern, body)
            if otp_match:
                # Store seen flag even if we searched by SINCE
                mail.store(num, '+FLAGS', '\\Seen')
                mail.logout()
                # Return the capture group if it exists, otherwise the whole match
                return otp_match.group(1) if otp_match.groups() else otp_match.group()

        mail.logout()
        return None

    except Exception as e:
        print(f"Email error for {service}: {e}")
        return None
