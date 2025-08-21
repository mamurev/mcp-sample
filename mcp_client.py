import sys
import json
import subprocess
import threading
import time
from queue import Queue, Empty
import logging

# Configure logging for the client
logging.basicConfig(level=logging.INFO, stream=sys.stderr, format='[CLIENT] %(message)s')

def reader_thread(pipe, queue, log_prefix):
    """Reads lines from a pipe and puts them on a queue."""
    try:
        for line in iter(pipe.readline, ''):
            logging.info(f"{log_prefix}: {line.strip()}")
            queue.put(line)
    except Exception as e:
        logging.error(f"Error in reader thread ({log_prefix}): {e}")
    finally:
        pipe.close()

class MCPClient:
    def __init__(self):
        self.proc = None
        self.request_id = 1
        self.responses = {}
        self.response_queue = Queue()

    def start_server(self):
        """Starts the MCP server as a subprocess."""
        command = [sys.executable, "mcp_server.py"]
        self.proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1 # Line-buffered
        )
        logging.info("MCP server process started.")

        # Start threads to read server's stdout and stderr
        self.stdout_thread = threading.Thread(target=self._read_responses)
        self.stdout_thread.daemon = True
        self.stdout_thread.start()

        self.stderr_thread = threading.Thread(
            target=reader_thread,
            args=(self.proc.stderr, Queue(), "SERVER_LOG")
        )
        self.stderr_thread.daemon = True
        self.stderr_thread.start()


    def _read_responses(self):
        """Reads and parses JSON-RPC responses from the server's stdout."""
        for line in iter(self.proc.stdout.readline, ''):
            try:
                response = json.loads(line)
                logging.info(f"Received from server: {json.dumps(response)}")
                if 'id' in response:
                    self.responses[response['id']] = response
            except json.JSONDecodeError:
                logging.error(f"Failed to decode JSON from server: {line.strip()}")
        self.proc.stdout.close()


    def send_request(self, method, params=None):
        """Sends a JSON-RPC request to the server."""
        req_id = self.request_id
        request = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
        }
        if params:
            request["params"] = params

        self.request_id += 1

        message = json.dumps(request)
        logging.info(f"Sending to server: {message}")

        self.proc.stdin.write(message + '\n')
        self.proc.stdin.flush()

        return req_id

    def send_notification(self, method, params=None):
        """Sends a JSON-RPC notification to the server."""
        notification = {
            "jsonrpc": "2.0",
            "method": method,
        }
        if params:
            notification["params"] = params

        message = json.dumps(notification)
        logging.info(f"Sending notification to server: {message}")

        self.proc.stdin.write(message + '\n')
        self.proc.stdin.flush()

    def get_response(self, req_id, timeout=5):
        """Waits for and retrieves a response for a given request ID."""
        start_time = time.time()
        while time.time() - start_time < timeout:
            if req_id in self.responses:
                return self.responses.pop(req_id)
            time.sleep(0.1)
        return None

    def stop_server(self):
        """Stops the server process."""
        if self.proc:
            self.proc.terminate()
            self.proc.wait(timeout=5)
            logging.info("MCP server process terminated.")

    def run_interaction(self):
        """Runs the full client-server interaction."""
        try:
            self.start_server()

            # 1. Initialize
            print("\n--- 1. Initializing Connection ---")
            init_id = self.send_request("initialize", {
                "protocolVersion": "2025-06-18",
                "clientInfo": {"name": "simple-python-mcp-client"},
                "capabilities": {}
            })
            init_response = self.get_response(init_id)
            print("Initialize Response:", json.dumps(init_response, indent=2))
            assert init_response is not None

            # 2. Send initialized notification
            print("\n--- 2. Sending Initialized Notification ---")
            self.send_notification("notifications/initialized")
            time.sleep(0.5) # Give server time to process

            # 3. List tools
            print("\n--- 3. Discovering Tools (tools/list) ---")
            list_id = self.send_request("tools/list")
            list_response = self.get_response(list_id)
            print("Tools List Response:", json.dumps(list_response, indent=2))
            assert list_response is not None

            # 4. Call a tool
            print("\n--- 4. Executing a Tool (tools/call) ---")
            tool_name = list_response['result']['tools'][0]['name']
            call_id = self.send_request("tools/call", {
                "name": tool_name,
                "arguments": {"message": "Hello MCP World!"}
            })
            call_response = self.get_response(call_id)
            print("Tool Call Response:", json.dumps(call_response, indent=2))
            assert call_response is not None

        except Exception as e:
            logging.error(f"An error occurred during interaction: {e}")
        finally:
            self.stop_server()

if __name__ == "__main__":
    client = MCPClient()
    client.run_interaction()
