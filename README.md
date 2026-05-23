# 📧 Gmail MCP Server

A standalone Gmail MCP server for AI assistants.

## Features

- ✅ `check_inbox` - List & preview emails
- ✅ `read_email` - Read full email content
- ✅ `send_email` - Send new emails
- ✅ `reply_email` - Reply with auto-threading
- ✅ `delete_email` - Trash emails
- ✅ `search_emails` - Gmail query search

## Setup

### 1. Google Cloud Console

1. Create project → Enable Gmail API
2. Create OAuth2 Desktop credentials
3. Download `credentials.json`

### 2. Authenticate

```bash
pip install -r requirements.txt
python authenticate.py
```

### 3. Configure

**Local:** Place `token.json` next to `server.py`

**Cloud:** Set env var:
```bash
export GOOGLE_USER_TOKEN_JSON='$(cat token.json)'
```

### 4. Run

```bash
python server.py
```

## MCP Config

```json
{
  "mcpServers": {
    "gmail": {
      "command": "python",
      "args": ["/path/to/gmail-mcp-server/server.py"]
    }
  }
}
```

## License

MIT
