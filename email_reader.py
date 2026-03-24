import imaplib
import email
import re

SERVICE_SENDERS = {
    "netflix":     "netflix.com",
    "disney":      "disneyplus.com",
    "crunchyroll": "crunchyroll.com",
    "primevideo":  "amazon.com",
}

OTP_PATTERNS = {
    "netflix":     r'\b\d{4,6}\b',
    "disney":      r'\b\d{6}\b',
    "crunchyroll": r'\b\d{6}\b',
    "primevideo":  r'\b\d{6}\b',
}


def fetch_otp(email_addr, app_password, imap_server, service="netflix"):
    service       = service.lower()
    sender_domain = SERVICE_SENDERS.get(service, "netflix.com")
    otp_pattern   = OTP_PATTERNS.get(service, r'\b\d{4,6}\b')

    try:
        mail = imaplib.IMAP4_SSL(imap_server)
        mail.login(email_addr, app_password)
        mail.select("inbox")

        _, data = mail.search(None, f'(UNSEEN FROM "{sender_domain}")')
        ids = data[0].split()

        if not ids:
            mail.logout()
            return None

        for num in reversed(ids):
            _, msg_data = mail.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="ignore")
                        break
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            otp = re.search(otp_pattern, body)
            if otp:
                mail.store(num, '+FLAGS', '\\Seen')
                mail.logout()
                return otp.group()

        mail.logout()
        return None

    except Exception as e:
        print(f"Email error: {e}")
        return None
