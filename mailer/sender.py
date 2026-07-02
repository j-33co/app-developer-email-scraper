import smtplib
import ssl
import yagmail
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def send(account: dict, to: str, subject: str, body: str) -> tuple[bool, str]:
    """
    Send an email using the given account dict.
    Returns (success: bool, error_message: str)
    """
    provider = account.get("provider", "smtp")
    email = account["email"]
    password = account["app_password"]

    try:
        if provider == "gmail":
            yag = yagmail.SMTP(email, password)
            yag.send(to=to, subject=subject, contents=body)
            yag.close()
            return True, ""

        else:
            # Generic SMTP (Mail.ru, Outlook, Yahoo, custom)
            host = account.get("smtp_host", "")
            port = int(account.get("smtp_port", 465))
            context = ssl.create_default_context()

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = email
            msg["To"] = to
            msg.attach(MIMEText(body, "plain"))

            if port == 465:
                with smtplib.SMTP_SSL(host, port, context=context) as server:
                    server.login(email, password)
                    server.sendmail(email, to, msg.as_string())
            else:
                with smtplib.SMTP(host, port) as server:
                    server.starttls(context=context)
                    server.login(email, password)
                    server.sendmail(email, to, msg.as_string())

            return True, ""

    except Exception as e:
        return False, str(e)
