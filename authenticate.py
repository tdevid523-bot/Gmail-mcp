"""One-time OAuth2 authentication script for Gmail MCP Server.

Usage:
    python authenticate.py

This will open a browser window for you to sign in with Google.
After authentication, it saves token.json in the current directory.
"""

import os
import json
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.readonly',
]

def main():
    creds = None
    
    # Check if token.json already exists
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    # If credentials are valid, we're done
    if creds and creds.valid:
        print("✅ Already authenticated! token.json is valid.")
        return
    
    # Refresh if expired
    if creds and creds.expired and creds.refresh_token:
        print("🔄 Refreshing expired token...")
        creds.refresh(Request())
        with open('token.json', 'w') as f:
            f.write(creds.to_json())
        print("✅ Token refreshed and saved!")
        return
    
    # New authentication
    if not os.path.exists('credentials.json'):
        print("❌ credentials.json not found!")
        print("Please download it from Google Cloud Console:")
        print("1. Go to https://console.cloud.google.com/")
        print("2. Enable Gmail API")
        print("3. Create OAuth2 Desktop credentials")
        print("4. Download credentials.json to this directory")
        return
    
    print("🔐 Starting OAuth2 authentication...")
    flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
    creds = flow.run_local_server(port=0)
    
    # Save token
    with open('token.json', 'w') as f:
        f.write(creds.to_json())
    
    print("✅ Authentication successful! token.json saved.")
    print("\n💡 For cloud deployment, set this environment variable:")
    print("GOOGLE_USER_TOKEN_JSON='" + creds.to_json() + "'")

if __name__ == '__main__':
    main()
