#!/usr/bin/env python3
"""
A simple test MCP server with a few tools for testing the CLI.
"""

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import asyncio
import json
from datetime import datetime


# Create the server
server = Server("test-server")


@server.list_tools()
async def list_tools():
    """List available tools."""
    return [
        Tool(
            name="echo",
            description="Echo back the input message",
            inputSchema={
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "The message to echo back"
                    }
                },
                "required": ["message"]
            }
        ),
        Tool(
            name="get_time",
            description="Get the current date and time",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="calculate",
            description="Perform a simple calculation",
            inputSchema={
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "A mathematical expression to evaluate (e.g., '2 + 2', '10 * 5')"
                    }
                },
                "required": ["expression"]
            }
        ),
        Tool(
            name="json_format",
            description="Format and pretty-print JSON",
            inputSchema={
                "type": "object",
                "properties": {
                    "json_string": {
                        "type": "string",
                        "description": "JSON string to format"
                    }
                },
                "required": ["json_string"]
            }
        )
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    """Handle tool calls."""
    
    if name == "echo":
        message = arguments.get("message", "")
        return [TextContent(type="text", text=f"Echo: {message}")]
    
    elif name == "get_time":
        now = datetime.now()
        return [TextContent(
            type="text", 
            text=f"Current time: {now.strftime('%Y-%m-%d %H:%M:%S')}"
        )]
    
    elif name == "calculate":
        expression = arguments.get("expression", "")
        try:
            # Only allow safe mathematical operations
            allowed_chars = set("0123456789+-*/(). ")
            if not all(c in allowed_chars for c in expression):
                return [TextContent(type="text", text="Error: Invalid characters in expression")]
            result = eval(expression)
            return [TextContent(type="text", text=f"{expression} = {result}")]
        except Exception as e:
            return [TextContent(type="text", text=f"Error: {str(e)}")]
    
    elif name == "json_format":
        json_string = arguments.get("json_string", "")
        try:
            parsed = json.loads(json_string)
            formatted = json.dumps(parsed, indent=2)
            return [TextContent(type="text", text=formatted)]
        except Exception as e:
            return [TextContent(type="text", text=f"Error parsing JSON: {str(e)}")]
    
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())

