import sys
import json
import logging

# Configure logging to stderr to avoid interfering with stdout/stdin communication
logging.basicConfig(level=logging.INFO, stream=sys.stderr, format='[SERVER] %(message)s')

def send_response(response):
    """Sends a JSON-RPC response to stdout."""
    message = json.dumps(response)
    logging.info(f"Sending: {message}")
    print(message)
    sys.stdout.flush()

def main():
    """Main loop to read requests from stdin and handle them."""
    logging.info("MCP Server started. Waiting for requests...")

    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                logging.info("Input stream closed. Shutting down.")
                break

            request = json.loads(line)
            logging.info(f"Received: {json.dumps(request)}")

            request_id = request.get("id")
            method = request.get("method")

            if method == "initialize":
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "protocolVersion": "2025-06-18",
                        "serverInfo": {
                            "name": "simple-python-mcp-server",
                            "version": "0.1.0"
                        },
                        "capabilities": {
                            "tools": { "listChanged": False },
                            "resources": {}
                        }
                    }
                }
                send_response(response)

            elif method == "notifications/initialized":
                # This is a notification, no response needed.
                logging.info("Received initialized notification from client.")

            elif method == "tools/list":
                response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "tools": [
                            {
                                "name": "echo_tool",
                                "title": "Echo Tool",
                                "description": "A simple tool that echoes back the input.",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "message": {
                                            "type": "string",
                                            "description": "The message to echo."
                                        }
                                    },
                                    "required": ["message"]
                                }
                            }
                        ]
                    }
                }
                send_response(response)

            elif method == "tools/call":
                params = request.get("params", {})
                tool_name = params.get("name")

                if tool_name == "echo_tool":
                    arguments = params.get("arguments", {})
                    echo_message = arguments.get("message", "No message provided.")
                    response = {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "result": {
                            "content": [
                                {
                                    "type": "text",
                                    "text": f"Echo: {echo_message}"
                                }
                            ]
                        }
                    }
                    send_response(response)
                else:
                    # Tool not found error
                    error_response = {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "error": {
                            "code": -32601,
                            "message": f"Method not found: Tool '{tool_name}' is not available."
                        }
                    }
                    send_response(error_response)

            else:
                # Method not found error
                error_response = {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method}"
                    }
                }
                send_response(error_response)

        except json.JSONDecodeError:
            logging.error("Failed to decode JSON from stdin.")
        except Exception as e:
            logging.error(f"An unexpected error occurred: {e}")
            break

if __name__ == "__main__":
    main()
