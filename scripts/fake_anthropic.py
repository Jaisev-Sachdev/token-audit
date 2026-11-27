"""A stand-in for the Anthropic API on 127.0.0.1:4010, used only to test logging for free.

It answers every POST with a fixed message whose usage block includes cache fields,
so we can check that the proxy logger records them correctly without spending money.
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

USAGE = {"input_tokens": 100, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 3000, "output_tokens": 50}
MESSAGE = {
    "id": "msg_fake",
    "type": "message",
    "role": "assistant",
    "model": "claude-haiku-5-5",
    "content": [{"type": "text", "text": "fake reply"}],
    "stop_reason": "end_turn",
    "stop_sequence": None,
    "usage": USAGE,
}


def sse(event: str, data: dict) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if body.get("stream"):
            start = dict(MESSAGE, content=[], stop_reason=None, usage=dict(USAGE, output_tokens=1))
            out = sse("message_start", {"type": "message_start", "message": start})
            out += sse("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}})
            out += sse("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "fake reply"}})
            out += sse("content_block_stop", {"type": "content_block_stop", "index": 0})
            out += sse("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 50}})
            out += sse("message_stop", {"type": "message_stop"})
            content_type = "text/event-stream"
        else:
            out = json.dumps(MESSAGE).encode()
            content_type = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


HTTPServer(("127.0.0.1", 4010), Handler).serve_forever()
