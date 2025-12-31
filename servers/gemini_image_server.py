#!/usr/bin/env python3
"""
MCP Server for Gemini Image Generation.
Uses the Gemini 2.5 Flash Image model (Nano Banana) for image generation.

Reference: https://ai.google.dev/gemini-api/docs/image-generation

Setup:
    1. Get an API key from https://aistudio.google.com/app/apikey
    2. Set GEMINI_API_KEY environment variable or add to .env file
"""

import asyncio
import base64
import os
import json
from datetime import datetime
from pathlib import Path
from io import BytesIO
from dotenv import load_dotenv

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent, ImageContent

from google import genai
from google.genai import types
from PIL import Image
import numpy as np

# Load environment variables
load_dotenv()

# Initialize the Gemini client
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Create output directory for generated images
OUTPUT_DIR = Path(__file__).parent.parent / "generated_images"
OUTPUT_DIR.mkdir(exist_ok=True)

# Create the MCP server
server = Server("gemini-image-server")


def validate_output_dir(output_dir: str | None) -> tuple[Path | None, dict | None]:
    """
    Validate the requested output directory.
    
    Returns:
        (resolved_path, None) if valid (or not provided, in which case OUTPUT_DIR is used)
        (None, error_payload) if invalid.
    """
    if not output_dir:
        return OUTPUT_DIR, None
    
    out_path = Path(output_dir)
    if not out_path.exists() or not out_path.is_dir():
        return None, {
            "success": False,
            "error": "Output directory does not exist or is not a directory",
            "output_dir": output_dir,
        }
    
    return out_path, None


def remove_green_screen(image_bytes: bytes, tolerance: int = 60) -> bytes:
    """
    Remove green screen background and make it transparent.
    
    Args:
        image_bytes: Raw image bytes
        tolerance: How much variation from pure green to allow (0-255)
    
    Returns:
        PNG image bytes with transparent background
    """
    # Load image
    img = Image.open(BytesIO(image_bytes))
    img = img.convert("RGBA")
    
    # Convert to numpy array for faster processing
    data = np.array(img)
    
    # Extract RGB channels
    r, g, b, a = data[:, :, 0], data[:, :, 1], data[:, :, 2], data[:, :, 3]
    
    # Define green screen detection criteria:
    # - Green channel should be high
    # - Green should be significantly higher than red and blue
    # - The difference between green and other channels should be significant
    green_mask = (
        (g > 100) &  # Green channel is reasonably bright
        (g > r + 30) &  # Green is significantly more than red
        (g > b + 30) &  # Green is significantly more than blue
        (r < 200) &  # Red isn't too high (avoiding white/yellow)
        (b < 200)  # Blue isn't too high (avoiding cyan/white)
    )
    
    # Also catch bright/pure green shades
    pure_green_mask = (
        (g > 150) &
        (g > r * 1.3) &
        (g > b * 1.3)
    )
    
    # Combine masks
    combined_mask = green_mask | pure_green_mask
    
    # Set alpha to 0 for green pixels
    data[:, :, 3] = np.where(combined_mask, 0, 255)
    
    # Create new image
    result = Image.fromarray(data, "RGBA")
    
    # Save to bytes
    output = BytesIO()
    result.save(output, format="PNG")
    return output.getvalue()


@server.list_tools()
async def list_tools():
    """List available image generation tools."""
    return [
        Tool(
            name="generate_image",
            description="Generate an image from a text description using Gemini 2.5 Flash Image (Nano Banana). Returns the path to the saved image.",
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "A detailed text description of the image to generate"
                    },
                    "aspect_ratio": {
                        "type": "string",
                        "description": "Aspect ratio for the image. Options: 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9. Default: 1:1",
                        "enum": ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"],
                        "default": "1:1"
                    },
                    "filename": {
                        "type": "string",
                        "description": "Optional base filename for the output image (without extension or path). If not provided, a timestamp will be used."
                    },
                    "output_dir": {
                        "type": "string",
                        "description": "Optional directory path where the image file will be saved. If provided, it MUST already exist and be a directory or the call will fail. If not provided, the default generated_images directory is used."
                    }
                },
                "required": ["prompt"]
            }
        ),
        Tool(
            name="generate_image_pro",
            description="Generate a high-quality image using Gemini 3 Pro Image Preview (Nano Banana Pro). Supports up to 4K resolution with advanced composition.",
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "A detailed text description of the image to generate"
                    },
                    "aspect_ratio": {
                        "type": "string",
                        "description": "Aspect ratio for the image. Options: 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9. Default: 1:1",
                        "enum": ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"],
                        "default": "1:1"
                    },
                    "image_size": {
                        "type": "string",
                        "description": "Image resolution. Options: 1K, 2K, 4K. Default: 1K",
                        "enum": ["1K", "2K", "4K"],
                        "default": "1K"
                    },
                    "filename": {
                        "type": "string",
                        "description": "Optional base filename for the output image (without extension or path). If not provided, a timestamp will be used."
                    },
                    "output_dir": {
                        "type": "string",
                        "description": "Optional directory path where the image file will be saved. If provided, it MUST already exist and be a directory or the call will fail. If not provided, the default generated_images directory is used."
                    }
                },
                "required": ["prompt"]
            }
        ),
        Tool(
            name="edit_image",
            description="Edit an existing image based on a text prompt. Provide the path to an image and describe the desired changes.",
            inputSchema={
                "type": "object",
                "properties": {
                    "image_path": {
                        "type": "string",
                        "description": "Path to the input image to edit"
                    },
                    "prompt": {
                        "type": "string",
                        "description": "Text description of the edits to make to the image"
                    },
                    "filename": {
                        "type": "string",
                        "description": "Optional base filename for the output image (without extension or path). If not provided, a timestamp will be used."
                    },
                    "output_dir": {
                        "type": "string",
                        "description": "Optional directory path where the edited image file will be saved. If provided, it MUST already exist and be a directory or the call will fail. If not provided, the default generated_images directory is used."
                    }
                },
                "required": ["image_path", "prompt"]
            }
        ),
        Tool(
            name="generate_image_transparent",
            description="Generate an image with a transparent background. The subject will be isolated without any background. Perfect for icons, stickers, logos, or images that need to be composited onto other backgrounds.",
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "A detailed text description of the subject to generate. Do NOT include background descriptions - the background will be made transparent automatically."
                    },
                    "aspect_ratio": {
                        "type": "string",
                        "description": "Aspect ratio for the image. Options: 1:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9. Default: 1:1",
                        "enum": ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"],
                        "default": "1:1"
                    },
                    "filename": {
                        "type": "string",
                        "description": "Optional base filename for the output image (without extension or path). If not provided, a timestamp will be used."
                    },
                    "output_dir": {
                        "type": "string",
                        "description": "Optional directory path where the transparent image file will be saved. If provided, it MUST already exist and be a directory or the call will fail. If not provided, the default generated_images directory is used."
                    }
                },
                "required": ["prompt"]
            }
        ),
        Tool(
            name="list_generated_images",
            description="List all images that have been generated in this session.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        )
    ]


def save_image_from_response(response, filename: str | None = None, output_dir: Path | None = None) -> tuple[str | None, str]:
    """
    Extract and save image from Gemini response.
    Returns tuple of (file_path, text_response).
    """
    text_response = ""
    file_path: Path | None = None
    
    # Use provided directory or default
    out_dir = output_dir or OUTPUT_DIR
    
    for part in response.candidates[0].content.parts:
        if hasattr(part, "text") and part.text:
            text_response = part.text
        elif hasattr(part, "inline_data") and part.inline_data:
            # Generate filename if not provided
            if not filename:
                filename = f"gemini_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            file_path = out_dir / f"{filename}.png"
            
            # Decode and save the image
            image_data = part.inline_data.data
            if isinstance(image_data, str):
                image_bytes = base64.b64decode(image_data)
            else:
                image_bytes = image_data
            
            with open(file_path, "wb") as f:
                f.write(image_bytes)
    
    return str(file_path) if file_path else None, text_response


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    """Handle tool calls."""
    
    if name == "generate_image":
        prompt = arguments.get("prompt", "")
        aspect_ratio = arguments.get("aspect_ratio", "1:1")
        filename = arguments.get("filename")
        output_dir = arguments.get("output_dir")
        resolved_dir, dir_error = validate_output_dir(output_dir)
        
        if dir_error:
            return [TextContent(type="text", text=json.dumps(dir_error, indent=2))]
        
        try:
            # Configure generation settings
            config = types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio=aspect_ratio
                )
            )
            
            response = client.models.generate_content(
                model="gemini-2.5-flash-image",
                contents=[prompt],
                config=config
            )
            
            file_path, text_response = save_image_from_response(response, filename, resolved_dir)
            
            result = {
                "success": True,
                "image_path": file_path,
                "model": "gemini-2.5-flash-image",
                "aspect_ratio": aspect_ratio,
                "prompt": prompt
            }
            if text_response:
                result["description"] = text_response
            
            return [TextContent(type="text", text=json.dumps(result, indent=2))]
            
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({
                "success": False,
                "error": str(e)
            }, indent=2))]
    
    elif name == "generate_image_pro":
        prompt = arguments.get("prompt", "")
        aspect_ratio = arguments.get("aspect_ratio", "1:1")
        image_size = arguments.get("image_size", "1K")
        filename = arguments.get("filename")
        output_dir = arguments.get("output_dir")
        resolved_dir, dir_error = validate_output_dir(output_dir)
        
        if dir_error:
            return [TextContent(type="text", text=json.dumps(dir_error, indent=2))]
        
        try:
            config = types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio=aspect_ratio,
                    image_size=image_size
                )
            )
            
            response = client.models.generate_content(
                model="gemini-3-pro-image-preview",
                contents=[prompt],
                config=config
            )
            
            file_path, text_response = save_image_from_response(response, filename, resolved_dir)
            
            result = {
                "success": True,
                "image_path": file_path,
                "model": "gemini-3-pro-image-preview",
                "aspect_ratio": aspect_ratio,
                "image_size": image_size,
                "prompt": prompt
            }
            if text_response:
                result["description"] = text_response
            
            return [TextContent(type="text", text=json.dumps(result, indent=2))]
            
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({
                "success": False,
                "error": str(e)
            }, indent=2))]
    
    elif name == "edit_image":
        image_path = arguments.get("image_path", "")
        prompt = arguments.get("prompt", "")
        filename = arguments.get("filename")
        output_dir = arguments.get("output_dir")
        resolved_dir, dir_error = validate_output_dir(output_dir)
        
        if dir_error:
            return [TextContent(type="text", text=json.dumps(dir_error, indent=2))]
        
        try:
            # Load the input image
            with open(image_path, "rb") as f:
                image_data = f.read()
            
            # Determine mime type
            if image_path.lower().endswith(".png"):
                mime_type = "image/png"
            elif image_path.lower().endswith((".jpg", ".jpeg")):
                mime_type = "image/jpeg"
            elif image_path.lower().endswith(".webp"):
                mime_type = "image/webp"
            elif image_path.lower().endswith(".gif"):
                mime_type = "image/gif"
            else:
                mime_type = "image/png"
            
            # Create the image part
            image_part = types.Part.from_bytes(
                data=image_data,
                mime_type=mime_type
            )
            
            config = types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"]
            )
            
            response = client.models.generate_content(
                model="gemini-2.5-flash-image",
                contents=[image_part, prompt],
                config=config
            )
            
            file_path, text_response = save_image_from_response(response, filename, resolved_dir)
            
            result = {
                "success": True,
                "image_path": file_path,
                "model": "gemini-2.5-flash-image",
                "input_image": image_path,
                "prompt": prompt
            }
            if text_response:
                result["description"] = text_response
            
            return [TextContent(type="text", text=json.dumps(result, indent=2))]
            
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({
                "success": False,
                "error": str(e)
            }, indent=2))]
    
    elif name == "generate_image_transparent":
        prompt = arguments.get("prompt", "")
        aspect_ratio = arguments.get("aspect_ratio", "1:1")
        filename = arguments.get("filename")
        output_dir = arguments.get("output_dir")
        resolved_dir, dir_error = validate_output_dir(output_dir)
        
        if dir_error:
            return [TextContent(type="text", text=json.dumps(dir_error, indent=2))]
        
        # Modify prompt to request green screen background
        green_screen_prompt = f"{prompt}. Place the subject on a solid bright green background (chroma key green, #00FF00). The background must be a uniform, flat, bright green color with no gradients, shadows, or variations. The subject should have clear, well-defined edges against the green background."
        
        try:
            # Configure generation settings
            config = types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(
                    aspect_ratio=aspect_ratio
                )
            )
            
            response = client.models.generate_content(
                model="gemini-2.5-flash-image",
                contents=[green_screen_prompt],
                config=config
            )
            
            # Extract image from response
            text_response = ""
            image_bytes = None
            
            for part in response.candidates[0].content.parts:
                if hasattr(part, 'text') and part.text:
                    text_response = part.text
                elif hasattr(part, 'inline_data') and part.inline_data:
                    image_data = part.inline_data.data
                    if isinstance(image_data, str):
                        image_bytes = base64.b64decode(image_data)
                    else:
                        image_bytes = image_data
            
            if not image_bytes:
                return [TextContent(type="text", text=json.dumps({
                    "success": False,
                    "error": "No image was generated"
                }, indent=2))]
            
            # Remove green screen and make transparent
            transparent_bytes = remove_green_screen(image_bytes)
            
            # Generate filename if not provided
            if not filename:
                filename = f"gemini_transparent_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # Use the validated output directory
            file_path = resolved_dir / f"{filename}.png"
            
            # Save the transparent image
            with open(file_path, "wb") as f:
                f.write(transparent_bytes)
            
            result = {
                "success": True,
                "image_path": str(file_path),
                "model": "gemini-2.5-flash-image",
                "aspect_ratio": aspect_ratio,
                "prompt": prompt,
                "transparent_background": True
            }
            if text_response:
                result["description"] = text_response
            
            return [TextContent(type="text", text=json.dumps(result, indent=2))]
            
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({
                "success": False,
                "error": str(e)
            }, indent=2))]
    
    elif name == "list_generated_images":
        try:
            images = list(OUTPUT_DIR.glob("*.png"))
            image_list = []
            for img in sorted(images, key=lambda x: x.stat().st_mtime, reverse=True):
                image_list.append({
                    "path": str(img),
                    "name": img.name,
                    "size_bytes": img.stat().st_size,
                    "created": datetime.fromtimestamp(img.stat().st_mtime).isoformat()
                })
            
            return [TextContent(type="text", text=json.dumps({
                "output_directory": str(OUTPUT_DIR),
                "image_count": len(image_list),
                "images": image_list
            }, indent=2))]
            
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({
                "error": str(e)
            }, indent=2))]
    
    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    """Run the MCP server."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream, 
            write_stream, 
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())

