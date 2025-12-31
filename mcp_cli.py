#!/usr/bin/env python3
"""
MCP CLI - A command-line interface for interacting with MCP servers.
Allows listing tools and executing them via terminal commands.
Supports both stdio-based and HTTP-based (SSE) MCP servers.
"""

import asyncio
import json
import sys
import argparse
from pathlib import Path
from contextlib import asynccontextmanager
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

# Directory containing MCP servers
SERVERS_DIR = Path(__file__).parent / "servers"

# Configuration file for HTTP servers
HTTP_SERVERS_CONFIG = Path(__file__).parent / "http_servers.json"


def load_http_servers_config() -> dict:
    """Load HTTP servers configuration from file."""
    if HTTP_SERVERS_CONFIG.exists():
        with open(HTTP_SERVERS_CONFIG, "r") as f:
            return json.load(f)
    return {}


@asynccontextmanager
async def connect_to_server(command: str, args: list[str] = None, env: dict = None):
    """Connect to an MCP server via stdio."""
    server_params = StdioServerParameters(
        command=command,
        args=args or [],
        env=env
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


@asynccontextmanager
async def connect_to_http_server(url: str, headers: dict = None):
    """Connect to an MCP server via Streamable HTTP."""
    async with streamablehttp_client(url, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def list_tools(command: str, args: list[str] = None, env: dict = None):
    """List all tools available from the MCP server."""
    async with connect_to_server(command, args, env) as session:
        tools = await session.list_tools()
        
        result = []
        for tool in tools.tools:
            tool_info = {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.inputSchema
            }
            result.append(tool_info)
        
        print(json.dumps(result, indent=2))


async def list_tools_http(url: str, headers: dict = None):
    """List all tools available from an HTTP MCP server."""
    async with connect_to_http_server(url, headers) as session:
        tools = await session.list_tools()
        
        result = []
        for tool in tools.tools:
            tool_info = {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.inputSchema
            }
            result.append(tool_info)
        
        print(json.dumps(result, indent=2))


async def call_tool(command: str, tool_name: str, tool_args: dict, 
                    server_args: list[str] = None, env: dict = None):
    """Call a specific tool on the MCP server."""
    async with connect_to_server(command, server_args, env) as session:
        result = await session.call_tool(tool_name, tool_args)
        
        # Format the result
        output = []
        for content in result.content:
            if hasattr(content, 'text'):
                output.append({"type": "text", "text": content.text})
            elif hasattr(content, 'data'):
                output.append({"type": "data", "data": content.data})
            else:
                output.append({"type": "unknown", "content": str(content)})
        
        print(json.dumps(output, indent=2))


async def call_tool_http(url: str, tool_name: str, tool_args: dict, headers: dict = None):
    """Call a specific tool on an HTTP MCP server."""
    async with connect_to_http_server(url, headers) as session:
        result = await session.call_tool(tool_name, tool_args)
        
        # Format the result
        output = []
        for content in result.content:
            if hasattr(content, 'text'):
                output.append({"type": "text", "text": content.text})
            elif hasattr(content, 'data'):
                output.append({"type": "data", "data": content.data})
            else:
                output.append({"type": "unknown", "content": str(content)})
        
        print(json.dumps(output, indent=2))


async def list_resources(command: str, args: list[str] = None, env: dict = None):
    """List all resources available from the MCP server."""
    async with connect_to_server(command, args, env) as session:
        resources = await session.list_resources()
        
        result = []
        for resource in resources.resources:
            resource_info = {
                "uri": resource.uri,
                "name": resource.name,
                "description": getattr(resource, 'description', None),
                "mimeType": getattr(resource, 'mimeType', None)
            }
            result.append(resource_info)
        
        print(json.dumps(result, indent=2))


async def list_resources_http(url: str, headers: dict = None):
    """List all resources available from an HTTP MCP server."""
    async with connect_to_http_server(url, headers) as session:
        resources = await session.list_resources()
        
        result = []
        for resource in resources.resources:
            resource_info = {
                "uri": resource.uri,
                "name": resource.name,
                "description": getattr(resource, 'description', None),
                "mimeType": getattr(resource, 'mimeType', None)
            }
            result.append(resource_info)
        
        print(json.dumps(result, indent=2))


async def read_resource(command: str, uri: str, 
                        server_args: list[str] = None, env: dict = None):
    """Read a specific resource from the MCP server."""
    async with connect_to_server(command, server_args, env) as session:
        result = await session.read_resource(uri)
        
        output = []
        for content in result.contents:
            if hasattr(content, 'text'):
                output.append({"type": "text", "text": content.text})
            elif hasattr(content, 'blob'):
                output.append({"type": "blob", "blob": content.blob})
            else:
                output.append({"type": "unknown", "content": str(content)})
        
        print(json.dumps(output, indent=2))


async def read_resource_http(url: str, uri: str, headers: dict = None):
    """Read a specific resource from an HTTP MCP server."""
    async with connect_to_http_server(url, headers) as session:
        result = await session.read_resource(uri)
        
        output = []
        for content in result.contents:
            if hasattr(content, 'text'):
                output.append({"type": "text", "text": content.text})
            elif hasattr(content, 'blob'):
                output.append({"type": "blob", "blob": content.blob})
            else:
                output.append({"type": "unknown", "content": str(content)})
        
        print(json.dumps(output, indent=2))


async def list_prompts(command: str, args: list[str] = None, env: dict = None):
    """List all prompts available from the MCP server."""
    async with connect_to_server(command, args, env) as session:
        prompts = await session.list_prompts()
        
        result = []
        for prompt in prompts.prompts:
            prompt_info = {
                "name": prompt.name,
                "description": getattr(prompt, 'description', None),
                "arguments": [
                    {"name": arg.name, "description": getattr(arg, 'description', None), 
                     "required": getattr(arg, 'required', False)}
                    for arg in getattr(prompt, 'arguments', [])
                ]
            }
            result.append(prompt_info)
        
        print(json.dumps(result, indent=2))


async def list_prompts_http(url: str, headers: dict = None):
    """List all prompts available from an HTTP MCP server."""
    async with connect_to_http_server(url, headers) as session:
        prompts = await session.list_prompts()
        
        result = []
        for prompt in prompts.prompts:
            prompt_info = {
                "name": prompt.name,
                "description": getattr(prompt, 'description', None),
                "arguments": [
                    {"name": arg.name, "description": getattr(arg, 'description', None), 
                     "required": getattr(arg, 'required', False)}
                    for arg in getattr(prompt, 'arguments', [])
                ]
            }
            result.append(prompt_info)
        
        print(json.dumps(result, indent=2))


async def get_server_info(server_path: Path) -> dict:
    """Get info about a single stdio server including its tools."""
    try:
        async with connect_to_server("python", [str(server_path)]) as session:
            tools = await session.list_tools()
            
            tool_list = []
            for tool in tools.tools:
                tool_list.append({
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema
                })
            
            return {
                "name": server_path.stem,
                "path": str(server_path),
                "type": "stdio",
                "status": "ok",
                "tools": tool_list
            }
    except Exception as e:
        return {
            "name": server_path.stem,
            "path": str(server_path),
            "type": "stdio",
            "status": "error",
            "error": str(e),
            "tools": []
        }


async def get_http_server_info(name: str, config: dict) -> dict:
    """Get info about a single HTTP server including its tools."""
    url = config.get("url")
    headers = config.get("headers")
    
    try:
        async with connect_to_http_server(url, headers) as session:
            tools = await session.list_tools()
            
            tool_list = []
            for tool in tools.tools:
                tool_list.append({
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.inputSchema
                })
            
            return {
                "name": name,
                "url": url,
                "type": "http",
                "status": "ok",
                "tools": tool_list
            }
    except Exception as e:
        return {
            "name": name,
            "url": url,
            "type": "http",
            "status": "error",
            "error": str(e),
            "tools": []
        }


async def list_servers(servers_dir: Path = None, verbose: bool = False):
    """Discover all MCP servers (stdio and HTTP) and list their tools."""
    if servers_dir is None:
        servers_dir = SERVERS_DIR
    
    all_servers = []
    stdio_servers = []
    http_servers = []
    
    # Find stdio servers (Python files in servers directory)
    if servers_dir.exists():
        server_files = list(servers_dir.glob("*.py"))
        stdio_tasks = [get_server_info(server_path) for server_path in server_files]
        if stdio_tasks:
            stdio_servers = await asyncio.gather(*stdio_tasks)
    
    # Find HTTP servers from config file
    http_config = load_http_servers_config()
    if http_config:
        http_tasks = [get_http_server_info(name, config) for name, config in http_config.items()]
        if http_tasks:
            http_servers = await asyncio.gather(*http_tasks)
    
    all_servers = list(stdio_servers) + list(http_servers)
    
    if not all_servers:
        print(json.dumps({
            "servers_directory": str(servers_dir),
            "http_config": str(HTTP_SERVERS_CONFIG),
            "servers": [],
            "message": "No servers found"
        }))
        return
    
    # Build output
    if verbose:
        # Full output with all details
        output = {
            "servers_directory": str(servers_dir),
            "http_config": str(HTTP_SERVERS_CONFIG),
            "server_count": len(all_servers),
            "servers": all_servers
        }
    else:
        # Compact summary
        output = {
            "servers_directory": str(servers_dir),
            "http_config": str(HTTP_SERVERS_CONFIG),
            "server_count": len(all_servers),
            "servers": []
        }
        for server in all_servers:
            server_summary = {
                "name": server["name"],
                "type": server.get("type", "stdio"),
                "status": server["status"],
                "tools": [
                    {"name": t["name"], "description": t["description"]} 
                    for t in server.get("tools", [])
                ]
            }
            # Include path or url depending on type
            if server.get("type") == "http":
                server_summary["url"] = server.get("url")
            else:
                server_summary["path"] = server.get("path")
            
            if server["status"] == "error":
                server_summary["error"] = server.get("error")
            output["servers"].append(server_summary)
    
    print(json.dumps(output, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="MCP CLI - Interact with MCP servers from the command line",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List tools from a stdio MCP server
  python mcp_cli.py list-tools --command uvx --args mcp-server-fetch

  # List tools from an HTTP MCP server
  python mcp_cli.py list-tools --url http://127.0.0.1:3845/mcp

  # Call a tool on stdio server
  python mcp_cli.py call-tool --command uvx --args mcp-server-fetch --tool fetch --tool-args '{"url": "https://example.com"}'

  # Call a tool on HTTP server
  python mcp_cli.py call-tool --url http://127.0.0.1:3845/mcp --tool get_figma_data --tool-args @args.json

  # List all configured servers
  python mcp_cli.py list-servers
        """
    )
    
    subparsers = parser.add_subparsers(dest="action", help="Action to perform")
    
    # Common arguments for all subcommands (stdio and HTTP options)
    def add_common_args(subparser):
        # Stdio server options
        subparser.add_argument("--command", "-c", default=None,
                              help="Command to start a stdio MCP server (e.g., 'uvx', 'npx', 'python')")
        subparser.add_argument("--args", "-a", nargs="*", default=[],
                              help="Arguments to pass to the stdio command")
        subparser.add_argument("--env", "-e", type=json.loads, default=None,
                              help="Environment variables as JSON object (stdio only)")
        # HTTP server options
        subparser.add_argument("--url", default=None,
                              help="URL for HTTP MCP server (e.g., 'http://127.0.0.1:3845/mcp')")
        subparser.add_argument("--headers", type=json.loads, default=None,
                              help="HTTP headers as JSON object (HTTP only)")
    
    # list-tools subcommand
    list_tools_parser = subparsers.add_parser("list-tools", help="List available tools")
    add_common_args(list_tools_parser)
    
    # call-tool subcommand
    call_tool_parser = subparsers.add_parser("call-tool", help="Call a tool")
    add_common_args(call_tool_parser)
    call_tool_parser.add_argument("--tool", "-t", required=True,
                                  help="Name of the tool to call")
    call_tool_parser.add_argument("--tool-args", "-ta", default="{}",
                                  help="Tool arguments as JSON object or @filename to read from file")
    
    # list-resources subcommand
    list_resources_parser = subparsers.add_parser("list-resources", help="List available resources")
    add_common_args(list_resources_parser)
    
    # read-resource subcommand
    read_resource_parser = subparsers.add_parser("read-resource", help="Read a resource")
    add_common_args(read_resource_parser)
    read_resource_parser.add_argument("--uri", "-u", required=True,
                                      help="URI of the resource to read")
    
    # list-prompts subcommand
    list_prompts_parser = subparsers.add_parser("list-prompts", help="List available prompts")
    add_common_args(list_prompts_parser)
    
    # list-servers subcommand (discovers all servers in the servers directory)
    list_servers_parser = subparsers.add_parser("list-servers", 
        help="Discover all MCP servers and their tools")
    list_servers_parser.add_argument("--dir", "-d", default=None,
                                     help="Directory to scan for servers (defaults to ./servers)")
    list_servers_parser.add_argument("--verbose", "-v", action="store_true",
                                     help="Include full tool schemas in output")
    
    args = parser.parse_args()
    
    if not args.action:
        parser.print_help()
        sys.exit(1)
    
    # Helper to determine if using HTTP or stdio
    def is_http_mode():
        return getattr(args, 'url', None) is not None
    
    def validate_server_args():
        if hasattr(args, 'url') and hasattr(args, 'command'):
            if args.url and args.command:
                print(json.dumps({"error": "Specify either --url (HTTP) or --command (stdio), not both"}), file=sys.stderr)
                sys.exit(1)
            if not args.url and not args.command:
                print(json.dumps({"error": "Specify either --url (HTTP) or --command (stdio)"}), file=sys.stderr)
                sys.exit(1)
    
    try:
        if args.action == "list-tools":
            validate_server_args()
            if is_http_mode():
                asyncio.run(list_tools_http(args.url, args.headers))
            else:
                asyncio.run(list_tools(args.command, args.args, args.env))
        elif args.action == "call-tool":
            validate_server_args()
            # Parse tool args from JSON string or file
            tool_args_str = args.tool_args
            if tool_args_str.startswith("@"):
                # Read from file
                with open(tool_args_str[1:], "r") as f:
                    tool_args = json.load(f)
            else:
                tool_args = json.loads(tool_args_str)
            if is_http_mode():
                asyncio.run(call_tool_http(args.url, args.tool, tool_args, args.headers))
            else:
                asyncio.run(call_tool(args.command, args.tool, tool_args, args.args, args.env))
        elif args.action == "list-resources":
            validate_server_args()
            if is_http_mode():
                asyncio.run(list_resources_http(args.url, args.headers))
            else:
                asyncio.run(list_resources(args.command, args.args, args.env))
        elif args.action == "read-resource":
            validate_server_args()
            if is_http_mode():
                asyncio.run(read_resource_http(args.url, args.uri, args.headers))
            else:
                asyncio.run(read_resource(args.command, args.uri, args.args, args.env))
        elif args.action == "list-prompts":
            validate_server_args()
            if is_http_mode():
                asyncio.run(list_prompts_http(args.url, args.headers))
            else:
                asyncio.run(list_prompts(args.command, args.args, args.env))
        elif args.action == "list-servers":
            servers_dir = Path(args.dir) if args.dir else None
            asyncio.run(list_servers(servers_dir, args.verbose))
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

