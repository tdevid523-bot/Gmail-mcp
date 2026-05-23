import os
import sys
import json
import base64
import re
import asyncio
import datetime

from mcp.server.fastmcp import FastMCP
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from email.mime.text import MIMEText

mcp = FastMCP("Gmail MCP Server")

GMAIL_SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.readonly',
]


def get_gmail_service():
    """Authenticate with Gmail API using OAuth2 credentials.
    
    Supports two modes:
    1. Token from environment variable GOOGLE_USER_TOKEN_JSON (for cloud deployment)
    2. Local token.json file (for local development)
    """
    creds = None
    
    # Mode 1: Token from environment variable
    token_data = os.environ.get("GOOGLE_USER_TOKEN_JSON", "").strip()
    if token_data:
        try:
            creds = Credentials.from_authorized_user_info(json.loads(token_data), GMAIL_SCOPES)
        except Exception as e:
            print(f"❌ Failed to parse GOOGLE_USER_TOKEN_JSON: {e}")
            return None
    
    # Mode 2: Local token.json file
    if not creds or not creds.valid:
        token_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "token.json")
        if os.path.exists(token_path):
            try:
                creds = Credentials.from_authorized_user_file(token_path, GMAIL_SCOPES)
            except Exception as e:
                print(f"❌ Failed to load token.json: {e}")
                return None
    
    # Refresh expired token
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            token_data = json.loads(creds.to_json())
            os.environ["GOOGLE_USER_TOKEN_JSON"] = json.dumps(token_data)
        except Exception as e:
            print(f"❌ Failed to refresh token: {e}")
            return None
    
    if not creds or not creds.valid:
        return None
        
    return build('gmail', 'v1', credentials=creds)


def parse_email_body(payload: dict) -> str:
    """Recursively extract plain text body from Gmail message payload."""
    # 1. Plain text
    if payload.get('mimeType') == 'text/plain' and 'data' in payload.get('body', {}):
        body_data = payload['body']['data']
        body_data += "=" * ((4 - len(body_data) % 4) % 4)
        return base64.urlsafe_b64decode(body_data).decode('utf-8', errors='ignore')
    
    # 2. HTML -> strip tags
    if payload.get('mimeType') == 'text/html' and 'data' in payload.get('body', {}):
        body_data = payload['body']['data']
        body_data += "=" * ((4 - len(body_data) % 4) % 4)
        html = base64.urlsafe_b64decode(body_data).decode('utf-8', errors='ignore')
        clean = re.sub(r'<style.*?>.*?</style>', '', html, flags=re.IGNORECASE | re.DOTALL)
        clean = re.sub(r'<script.*?>.*?</script>', '', clean, flags=re.IGNORECASE | re.DOTALL)
        clean = re.sub(r'<[^>]+>', '\n', clean)
        return re.sub(r'\n\s*\n', '\n', clean).strip()
    
    # 3. Multipart -> recurse
    if 'parts' in payload:
        for part in payload['parts']:
            if part.get('mimeType') == 'text/plain':
                result = parse_email_body(part)
                if result:
                    return result
        for part in payload['parts']:
            if part.get('mimeType') == 'text/html':
                result = parse_email_body(part)
                if result:
                    return result
        for part in payload['parts']:
            result = parse_email_body(part)
            if result:
                return result
    
    return ""


def clean_email_body(text: str) -> str:
    """Clean quoted/replied content from email body."""
    if not text:
        return ""
    markers = [
        "------------------ 原始邮件 ------------------",
        "--- Original Message ---",
        "________________________________",
        "------------------ Original ------------------",
    ]
    for marker in markers:
        if marker in text:
            text = text.split(marker)[0]
    text = re.split(r'\n\s*On\s+.*?wrote:\s*\n', text, flags=re.IGNORECASE)[0]
    text = re.split(r'\n\s*在\s+.*?写道[：:]\s*\n', text)[0]
    return text.strip()


def _get_headers(msg_data: dict) -> dict:
    """Extract common headers from a Gmail message."""
    headers = msg_data.get('payload', {}).get('headers', [])
    result = {
        'subject': 'No Subject',
        'from': 'Unknown',
        'date': 'Unknown',
        'to': '',
    }
    for h in headers:
        name = h.get('name', '').lower()
        if name == 'subject':
            result['subject'] = h.get('value', 'No Subject')
        elif name == 'from':
            result['from'] = h.get('value', 'Unknown')
        elif name == 'date':
            result['date'] = h.get('value', 'Unknown')
        elif name == 'to':
            result['to'] = h.get('value', '')
    return result


@mcp.tool()
async def check_inbox(max_results: int = 15, query: str = "label:INBOX") -> str:
    """Check Gmail inbox for recent emails.
    
    Args:
        max_results: Maximum number of emails to return (default 15)
        query: Gmail search query (default 'label:INBOX')
    """
    service = await asyncio.to_thread(get_gmail_service)
    if not service:
        return "❌ Gmail authentication failed. Please check your credentials."
    
    def _fetch():
        results = service.users().messages().list(
            userId='me', q=query, maxResults=max_results
        ).execute()
        messages = results.get('messages', [])
        if not messages:
            return "📭 No emails found."
        
        unread_list = []
        read_list = []
        
        for msg in messages:
            m_meta = service.users().messages().get(
                userId='me', id=msg['id'], format='metadata',
                metadataHeaders=['Subject', 'From', 'Date']
            ).execute()
            
            headers = _get_headers(m_meta)
            labels = m_meta.get('labelIds', [])
            is_unread = 'UNREAD' in labels
            
            entry = {
                'id': msg['id'],
                'thread_id': m_meta.get('threadId', ''),
                'subject': headers['subject'],
                'from': headers['from'],
                'date': headers['date'],
                'snippet': m_meta.get('snippet', ''),
            }
            
            if is_unread:
                if len(unread_list) < 5:
                    m_full = service.users().messages().get(
                        userId='me', id=msg['id'], format='full'
                    ).execute()
                    raw_body = parse_email_body(m_full.get('payload', {}))
                    clean_body = clean_email_body(raw_body)
                    entry['body_preview'] = clean_body[:1000] if clean_body else entry['snippet']
                unread_list.append(entry)
            else:
                read_list.append(entry)
        
        return unread_list, read_list
    
    try:
        result = await asyncio.to_thread(_fetch)
        if isinstance(result, str):
            return result
        
        unread_list, read_list = result
        output = "📬 **Gmail Inbox**\n\n"
        
        if unread_list:
            output += "🆕 **Unread Emails:**\n"
            for e in unread_list:
                output += f"\n---\n"
                output += f"📧 ID: `{e['id']}`\n"
                output += f"📅 Date: {e['date']}\n"
                output += f"👤 From: {e['from']}\n"
                output += f"📌 Subject: {e['subject']}\n"
                if 'body_preview' in e:
                    output += f"📝 Body: {e['body_preview']}\n"
                else:
                    output += f"📝 Snippet: {e['snippet']}\n"
        else:
            output += "🆕 No unread emails.\n"
        
        if read_list:
            output += f"\n\n✅ **Read Emails ({len(read_list)}):**\n"
            for e in read_list:
                output += f"- `{e['id']}` | {e['date']} | {e['from']} | **{e['subject']}**\n"
        
        return output
        
    except Exception as e:
        return f"❌ Failed to check inbox: {e}"


@mcp.tool()
async def read_email(message_id: str) -> str:
    """Read the full content of a specific email by its ID.
    
    Args:
        message_id: The Gmail message ID (obtained from check_inbox)
    """
    service = await asyncio.to_thread(get_gmail_service)
    if not service:
        return "❌ Gmail authentication failed."
    
    def _read():
        m = service.users().messages().get(
            userId='me', id=message_id, format='full'
        ).execute()
        
        headers = _get_headers(m)
        raw_body = parse_email_body(m.get('payload', {}))
        full_text = raw_body.strip() if raw_body else m.get('snippet', 'Unable to parse body')
        
        labels = m.get('labelIds', [])
        status = 'Unread' if 'UNREAD' in labels else 'Read'
        
        return headers, full_text, status, m.get('threadId', '')
    
    try:
        headers, body, status, thread_id = await asyncio.to_thread(_read)
        
        output = f"📧 **Full Email**\n\n"
        output += f"📌 Subject: {headers['subject']}\n"
        output += f"👤 From: {headers['from']}\n"
        output += f"👤 To: {headers['to']}\n"
        output += f"📅 Date: {headers['date']}\n"
        output += f"🏷️ Status: {status}\n"
        output += f"🧵 Thread: {thread_id}\n"
        output += f"🆔 ID: {message_id}\n"
        output += f"\n---\n\n{body}"
        
        return output
    except Exception as e:
        return f"❌ Failed to read email: {e}"


@mcp.tool()
async def send_email(to: str, subject: str, body: str) -> str:
    """Send a new email.
    
    Args:
        to: Recipient email address
        subject: Email subject line
        body: Email body text
    """
    service = await asyncio.to_thread(get_gmail_service)
    if not service:
        return "❌ Gmail authentication failed."
    
    def _send():
        message = MIMEText(body)
        message['to'] = to
        message['subject'] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        
        result = service.users().messages().send(
            userId='me', body={'raw': raw}
        ).execute()
        return result
    
    try:
        result = await asyncio.to_thread(_send)
        return f"✅ Email sent!\n📧 To: {to}\n📌 Subject: {subject}\n🆔 ID: {result.get('id', 'unknown')}"
    except Exception as e:
        return f"❌ Failed to send email: {e}"


@mcp.tool()
async def reply_email(message_id: str, body: str, mark_read: bool = True) -> str:
    """Reply to an existing email. Auto subject + threading.
    
    Args:
        message_id: ID of the email to reply to
        body: Reply body text
        mark_read: Mark original as read (default True)
    """
    service = await asyncio.to_thread(get_gmail_service)
    if not service:
        return "❌ Gmail authentication failed."
    
    def _reply():
        original = service.users().messages().get(
            userId='me', id=message_id, format='metadata',
            metadataHeaders=['Subject', 'From', 'To']
        ).execute()
        
        headers = _get_headers(original)
        thread_id = original.get('threadId', '')
        
        reply_subject = headers['subject']
        if not reply_subject.lower().startswith('re:'):
            reply_subject = f"Re: {reply_subject}"
        
        reply_to = headers['from']
        email_match = re.search(r'<([^>]+)>', reply_to)
        if email_match:
            reply_to = email_match.group(1)
        
        message = MIMEText(body)
        message['to'] = reply_to
        message['subject'] = reply_subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        
        send_body = {'raw': raw}
        if thread_id:
            send_body['threadId'] = thread_id
        
        result = service.users().messages().send(
            userId='me', body=send_body
        ).execute()
        
        if mark_read:
            try:
                service.users().messages().modify(
                    userId='me', id=message_id,
                    body={'removeLabelIds': ['UNREAD']}
                ).execute()
            except Exception:
                pass
        
        return result, reply_to, reply_subject
    
    try:
        result, replied_to, subject = await asyncio.to_thread(_reply)
        return f"✅ Reply sent!\n📧 To: {replied_to}\n📌 Subject: {subject}\n🆔 ID: {result.get('id', 'unknown')}"
    except Exception as e:
        return f"❌ Failed to reply: {e}"


@mcp.tool()
async def delete_email(message_id: str) -> str:
    """Move an email to trash.
    
    Args:
        message_id: The Gmail message ID to delete
    """
    service = await asyncio.to_thread(get_gmail_service)
    if not service:
        return "❌ Gmail authentication failed."
    
    try:
        await asyncio.to_thread(
            lambda: service.users().messages().trash(
                userId='me', id=message_id
            ).execute()
        )
        return f"✅ Email {message_id} moved to trash."
    except Exception as e:
        return f"❌ Failed to delete email: {e}"


@mcp.tool()
async def search_emails(query: str, max_results: int = 10) -> str:
    """Search emails using Gmail query syntax.
    
    Args:
        query: Gmail search query
        max_results: Maximum results (default 10)
    """
    return await check_inbox(max_results=max_results, query=query)


if __name__ == "__main__":
    print("📧 Gmail MCP Server starting...")
    mcp.run(transport='stdio')
