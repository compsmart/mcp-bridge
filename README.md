# MCP CLI Bridge

A command-line interface for interacting with MCP (Model Context Protocol) servers. This bridge allows AI coding agents with terminal access to use MCP tools without native MCP client support.

Supports both **stdio** and **HTTP** (Streamable HTTP) MCP servers.

## Overview

```
┌─────────────┐      Terminal       ┌─────────────┐      stdio      ┌────────────────┐
│  AI Agent   │ ──────────────────► │  mcp_cli.py │ ───────────────► │ Stdio Server   │
│  (Claude,   │                     │   (Bridge)  │                  │  (Python/Node) │
│   etc.)     │ ◄────────────────── │             │ ◄─────────────── │                │
└─────────────┘      JSON Output    │             │                  └────────────────┘
                                    │             │      HTTP/SSE    ┌────────────────┐
                                    │             │ ───────────────► │  HTTP Server   │
                                    │             │ ◄─────────────── │  (Figma, etc.) │
                                    └─────────────┘                  └────────────────┘
```

## Installation

```bash
# Clone or copy to your project
pip install mcp

# For Gemini image generation server
pip install google-genai python-dotenv
```

## Quick Start

### Stdio Servers

```bash
# List available tools from a stdio MCP server
python mcp_cli.py list-tools -c python -a path/to/server.py

# Call a tool with arguments from a JSON file
python mcp_cli.py call-tool -c python -a path/to/server.py -t tool_name -ta @args.json

# Call a tool with empty arguments
python mcp_cli.py call-tool -c python -a path/to/server.py -t get_time -ta "{}"
```

### HTTP Servers

```bash
# List tools from an HTTP MCP server
python mcp_cli.py list-tools --url http://127.0.0.1:3845/mcp

# Call a tool on an HTTP server
python mcp_cli.py call-tool --url http://127.0.0.1:3845/mcp -t get_figma_data -ta @args.json

# Discover all configured servers (stdio + HTTP)
python mcp_cli.py list-servers
```

## Commands

| Command | Description |
|---------|-------------|
| `list-servers` | Discover all configured servers (stdio + HTTP) |
| `list-tools` | List all available tools from an MCP server |
| `call-tool` | Execute a specific tool with arguments |
| `list-resources` | List available resources |
| `read-resource` | Read a specific resource by URI |
| `list-prompts` | List available prompts |

## Usage Examples

### List Tools

```bash
python mcp_cli.py list-tools -c python -a servers/test_server.py
```

Output:
```json
[
  {
    "name": "echo",
    "description": "Echo back the input message",
    "inputSchema": { ... }
  }
]
```

### Call a Tool

For tools with arguments, use a JSON file (recommended for PowerShell compatibility):

```bash
# Create args file
echo '{"message": "Hello World"}' > args.json

# Call the tool
python mcp_cli.py call-tool -c python -a servers/test_server.py -t echo -ta @args.json
```

For tools without arguments:
```bash
python mcp_cli.py call-tool -c python -a servers/test_server.py -t get_time -ta "{}"
```

### Using with uvx/npx

```bash
# Python MCP servers via uvx
python mcp_cli.py list-tools -c uvx -a mcp-server-fetch

# Node.js MCP servers via npx
python mcp_cli.py list-tools -c npx -a @modelcontextprotocol/server-filesystem /path/to/dir
```

## Included MCP Servers

### Test Server (`servers/test_server.py`)

A simple server for testing with basic tools:
- `echo` - Echo back a message
- `get_time` - Get current date/time
- `calculate` - Evaluate math expressions
- `json_format` - Pretty-print JSON

### Gemini Image Server (`servers/gemini_image_server.py`)

Generate images using Google's Gemini API:
- `generate_image` - Text-to-image (Gemini 2.5 Flash)
- `generate_image_pro` - High-quality text-to-image (Gemini 3 Pro, up to 4K)
- `edit_image` - Edit existing images with text prompts
- `list_generated_images` - List generated images

Setup:
1. Get API key from https://aistudio.google.com/app/apikey
2. Set `GEMINI_API_KEY` environment variable

## HTTP Servers

HTTP/SSE MCP servers are configured in `http_servers.json`:

```json
{
  "figma-desktop": {
    "type": "http",
    "url": "http://127.0.0.1:3845/mcp"
  },
  "another-server": {
    "type": "http",
    "url": "http://localhost:8080/mcp",
    "headers": {
      "Authorization": "Bearer your-token"
    }
  }
}
```

### Figma Desktop MCP Server

The Figma desktop app includes an MCP server for design-to-code workflows.

**Setup:**
1. Open the Figma Desktop App
2. Open a Figma Design File
3. Switch to Dev Mode (`Shift + D`)
4. Enable the MCP server in the right sidebar
5. The server runs at `http://127.0.0.1:3845/mcp`

**Usage:**
```bash
# List Figma tools
python mcp_cli.py list-tools --url http://127.0.0.1:3845/mcp

# Get data from Figma
echo '{"depth": 2}' > args.json
python mcp_cli.py call-tool --url http://127.0.0.1:3845/mcp -t get_figma_data -ta @args.json
```

## Using in Other Projects

Copy `mcp_cli.py` to your project or reference it by absolute path:

```bash
python C:/path/to/http_mcp/mcp_cli.py list-tools -c python -a your_server.py
```

## Creating Custom MCP Servers

```python
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import asyncio

server = Server("my-server")

@server.list_tools()
async def list_tools():
    return [
        Tool(
            name="my_tool",
            description="Does something useful",
            inputSchema={
                "type": "object",
                "properties": {
                    "input": {"type": "string", "description": "The input"}
                },
                "required": ["input"]
            }
        )
    ]

@server.call_tool()
async def call_tool(name: str, arguments: dict):
    if name == "my_tool":
        return [TextContent(type="text", text=f"Result: {arguments['input']}")]
    return [TextContent(type="text", text=f"Unknown tool: {name}")]

async def main():
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
```

## License

MIT

