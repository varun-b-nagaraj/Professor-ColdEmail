# === CONFIGURATION ===
SEND_START_HOUR = 22   # 24 hour clock
SEND_END_HOUR = 23
DELAY_BETWEEN_EMAILS = 10
MAX_EMAILS_PER_RUN = 300
REMOVE_DUPLICATE_EMAILS = False # Toggle true to remove duplicate emails from the CSV keeping only first occurance.
# Toggle false when testing to allow duplicate emails to be sent to your own address.

CSV_FILE = "Directory.csv"
LOG_FILE = "sent_log.json"
FAILED_FILE = "failed_log.json"
ERROR_LOG_FILE = "error_log.json"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
IMAP_SERVER = "imap.gmail.com"

# === LIBRARIES ===
import pandas as pd
import smtplib
import time
import os
import json
import re
import email
import imaplib
import html
from dotenv import load_dotenv
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formataddr

print("[INFO] Starting outreach script...")

# === HELPER FUNCTIONS ===  
def is_valid_email(email):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email))

def clean_value(value):
    if pd.isna(value):
        return ""
    return str(value).strip()

def validate_csv_columns(dataframe):
    required_columns = {"first_name", "last_name", "university", "email"}
    missing_columns = required_columns - set(dataframe.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Directory.csv is missing required columns: {missing}")

    incomplete_rows = dataframe[
        dataframe[list(required_columns)].apply(
            lambda column: column.map(clean_value).eq("")
        ).any(axis=1)
    ]
    if not incomplete_rows.empty:
        rows = ", ".join(str(index + 2) for index in incomplete_rows.index)
        raise ValueError(
            "First name, last name, university, and email are mandatory. "
            f"Check CSV row(s): {rows}"
        )

def is_within_sending_window():
    now = datetime.now()
    return SEND_START_HOUR <= now.hour < SEND_END_HOUR

def wait_until_start_time():
    while not is_within_sending_window():
        now = datetime.now()
        print(
            f"[WAIT] Waiting until sending window "
            f"({SEND_START_HOUR}:00-{SEND_END_HOUR}:00). "
            f"Current time: {now.strftime('%H:%M:%S')}"
        )
        time.sleep(60)

def check_bounced_emails():
    bounced = []
    try:
        mail = imaplib.IMAP4_SSL(IMAP_SERVER)
        mail.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        mail.select("inbox")
        status, messages = mail.search(None, 'SUBJECT "Delivery Status Notification"')

        for num in messages[0].split():
            _, data = mail.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(data[0][1])
            body = ""

            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body += part.get_payload(decode=True).decode(errors="ignore")
            else:
                body = msg.get_payload(decode=True).decode(errors="ignore")

            matches = re.findall(r"(?i)Final-Recipient:.*?;\s*(\S+@\S+)", body)
            bounced += matches

        mail.logout()
    except Exception as e:
        print(f"[BOUNCE ERROR] Could not check for bounced emails: {e}")
    return list(set(bounced))

def send_email(row):
    to_email = clean_value(row.get("email"))
    last_name = clean_value(row.get("last_name"))
    university = clean_value(row.get("university"))
    department = clean_value(row.get("department"))
    field = clean_value(row.get("field"))
    interest = clean_value(row.get("interest"))

    subject = f"Student interested in your research at {university}"

    affiliation = (
        f" in the {department} department at {university}"
        if department
        else f" at {university}"
    )
    if interest and field:
        research_sentence = (
            f"I was particularly drawn to your work in {interest}, as it aligns "
            f"closely with my interest in {field.lower()}."
        )
    elif interest:
        research_sentence = (
            f"I was particularly drawn to your work in {interest} and would "
            "welcome the opportunity to learn more about it."
        )
    elif field:
        research_sentence = (
            f"I am especially interested in your research in {field.lower()}."
        )
    else:
        research_sentence = (
            "I found your research compelling and would welcome the opportunity "
            "to learn more about it."
        )

    body_plain = f"""Dear Professor {last_name},

My name is Varun Bhadurgatte Nagaraj, and I am a high school student seeking an opportunity to gain meaningful research experience. I recently came across your work{affiliation}. {research_sentence}

I am writing to ask whether you might have an opportunity for a motivated student to assist with your research. I would be glad to contribute through literature reviews, data collection, programming, or other tasks that would be useful to your group while developing my research skills. If you are available, I would greatly appreciate the chance to speak briefly about your work and any ways I might become involved. I would also be happy to provide my resume or any additional information. Thank you for your time and consideration.

Best,
Varun Bhadurgatte Nagaraj
"""

    escaped_last_name = html.escape(last_name)
    escaped_affiliation = html.escape(affiliation)
    escaped_research_sentence = html.escape(research_sentence)

    body_html = f"""\
<html>
  <body style="font-family: Arial, sans-serif; color: #333;">
    <p>Dear Professor {escaped_last_name},</p>
    <p>My name is Varun Bhadurgatte Nagaraj, and I am a high school student seeking an opportunity to gain meaningful research experience. I recently came across your work{escaped_affiliation}. {escaped_research_sentence}</p>
    <p>I am writing to ask whether you might have an opportunity for a motivated student to assist with your research. I would be glad to contribute through literature reviews, data collection, programming, or other tasks that would be useful to your group while developing my research skills. If you are available, I would greatly appreciate the chance to speak briefly about your work and any ways I might become involved. I would also be happy to provide my resume or any additional information. Thank you for your time and consideration.</p>
    <p>Best,<br>
      Varun Bhadurgatte Nagaraj
    </p>
  </body>
</html>
"""

    msg = MIMEMultipart("alternative")
    msg['From'] = formataddr(("Varun Bhadurgatte Nagaraj", EMAIL_ADDRESS))
    msg['To'] = to_email
    msg['Subject'] = subject
    msg.add_header("Reply-To", EMAIL_ADDRESS)
    msg.attach(MIMEText(body_plain, 'plain'))
    msg.attach(MIMEText(body_html, 'html'))

    try:
        server.sendmail(EMAIL_ADDRESS, to_email, msg.as_string())
        print(f"[SEND] Professor outreach email sent to {to_email}")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to send to {to_email}: {e}")
        return False

# === LOAD ENV ===
load_dotenv()
EMAIL_ADDRESS = os.getenv("EMAIL_USER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASS")

print(f"[CONFIG] EMAIL_USER loaded: {'yes' if EMAIL_ADDRESS else 'no'}")
print(f"[CONFIG] EMAIL_PASS loaded: {'yes' if EMAIL_PASSWORD else 'no'}")

# === LOAD LOGS ===
sent_log = {}
failed_log = {}
if os.path.exists(LOG_FILE):
    with open(LOG_FILE, 'r') as f:
        sent_log = json.load(f)
if os.path.exists(FAILED_FILE):
    with open(FAILED_FILE, 'r') as f:
        failed_log = json.load(f)

# === CLEAN BOUNCES ===
bounced = check_bounced_emails()
print(f"[INFO] Detected {len(bounced)} bounces")
for b in bounced:
    if b in sent_log:
        del sent_log[b]
        failed_log[b] = {"reason": "bounce"}
        print(f"[CLEAN] Removed {b} from sent_log")

with open(LOG_FILE, 'w') as f:
    json.dump(sent_log, f, indent=2)
with open(FAILED_FILE, 'w') as f:
    json.dump(failed_log, f, indent=2)

# === CONNECT SMTP ===
print("Connecting to SMTP...")
try:
    server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
    server.starttls()
    server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
    print("SMTP connected.")
except Exception as e:
    print(f"SMTP error: {e}")
    exit(1)

# === LOAD CSV ===
df = pd.read_csv(CSV_FILE)
validate_csv_columns(df)
if REMOVE_DUPLICATE_EMAILS:
    df = df.drop_duplicates(subset=['email'])
df = df[df['email'].map(clean_value).map(is_valid_email)]
df = df[~df['email'].isin(sent_log.keys())]

# === WAIT FOR SEND WINDOW ===
wait_until_start_time()

# === SEND EMAILS ===
sent_count = 0
for _, row in df.iterrows():
    if not is_within_sending_window():
        print("Time window closed.")
        break
    if sent_count >= MAX_EMAILS_PER_RUN:
        print("Max email limit reached.")
        break

    email_address = clean_value(row['email'])
    if not is_valid_email(email_address):
        continue

    if send_email(row):
        sent_log[email_address] = {
            "professor": f"{clean_value(row.get('first_name'))} {clean_value(row.get('last_name'))}",
            "university": clean_value(row.get("university")),
            "date": datetime.now().strftime("%Y-%m-%d")
        }
        sent_count += 1
    else:
        failed_log[email_address] = {"reason": "send_error"}

    with open(LOG_FILE, 'w') as f:
        json.dump(sent_log, f, indent=2)
    with open(FAILED_FILE, 'w') as f:
        json.dump(failed_log, f, indent=2)

    time.sleep(DELAY_BETWEEN_EMAILS)

# === RETRY FAILED EMAILS ===
print("\n[RETRY] Retrying failed professor emails (not counted toward the limit)...")
retry_df = pd.read_csv(CSV_FILE)
validate_csv_columns(retry_df)
retry_df = retry_df[retry_df['email'].isin(failed_log.keys())]

for _, row in retry_df.iterrows():
    email_address = clean_value(row['email'])
    if email_address in sent_log:
        continue

    if send_email(row):
        sent_log[email_address] = {
            "professor": f"{clean_value(row.get('first_name'))} {clean_value(row.get('last_name'))}",
            "university": clean_value(row.get("university")),
            "date": datetime.now().strftime("%Y-%m-%d")
        }
        del failed_log[email_address]
        print(f"Retry succeeded: {email_address}")
    else:
        print(f"Retry failed: {email_address}")

    with open(LOG_FILE, 'w') as f:
        json.dump(sent_log, f, indent=2)
    with open(FAILED_FILE, 'w') as f:
        json.dump(failed_log, f, indent=2)

# === CLOSE SMTP ===
server.quit()
print(f"\nDONE: Sent {sent_count} new emails. Retried {len(retry_df)} failures.")
