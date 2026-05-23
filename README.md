# 📧 Gmail MCP 服务器

一个独立的 Gmail MCP（模型上下文协议）服务器，让 AI 助手帮你管理 Gmail 邮箱。

## ✨ 功能

| 工具 | 说明 |
|------|------------|
| `check_inbox` | 查看收件箱，支持 Gmail 搜索语法筛选 |
| `read_email` | 根据邮件 ID 读取完整邮件内容 |
| `send_email` | 发送新邮件 |
| `reply_email` | 回复邮件（自动关联主题、自动标已读） |
| `delete_email` | 把邮件移到回收站 |
| `search_emails` | 用 Gmail 语法搜索邮件 |

## 🚀 快速开始

### 第一步：获取 Google OAuth2 凭据

1. 打开 [Google Cloud 控制台](https://console.cloud.google.com/)
2. 创建一个新项目（或选一个已有的）
3. 启用 **Gmail API**
4. 进入 **API 和服务 → 凭据**
5. 点击 **创建凭据 → OAuth 客户端 ID**
6. 应用类型选 **桌面应用**
7. 下载 `credentials.json` 文件

### 第二步：登录授权

```bash
pip install -r requirements.txt
python authenticate.py
```

运行后会自动打开浏览器让你登录 Google 账号并授权，完成后会生成 `token.json` 文件。

### 第三步：配置 Token

**本地使用：** 把 `token.json` 放在 `server.py` 同目录下就行。

**云端部署：** 设置环境变量：

```bash
export GOOGLE_USER_TOKEN_JSON='$(cat token.json)'
```

### 第四步：启动

```bash
python server.py
```

## 🔧 接入 MCP 客户端

在你的 MCP 客户端配置文件里加上（比如 Claude Desktop、RikkaHub 等）：

```json
{
  "mcpServers": {
    "gmail": {
      "command": "python",
      "args": ["/你的路径/gmail-mcp-server/server.py"]
    }
  }
}
```

## 📂 文件说明

| 文件 | 说明 |
|------|------|
| `server.py` | MCP 服务器主程序 |
| `authenticate.py` | 一键 OAuth2 登录授权脚本 |
| `requirements.txt` | Python 依赖包 |
| `README.md` | 就是你正在看的这个 |

## 📄 开源协议

MIT