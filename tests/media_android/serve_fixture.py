"""Temporary loopback fixture, reached only via adb reverse test port 18767. No production Core."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[2]
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/v1/media/audio/jove-solar-2000':
            data=(ROOT/'build/jove-solar-2000.mp3').read_bytes()
            self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        else:
            self.send_response(404);self.send_header('Content-Length','0');self.end_headers()
    def do_POST(self):
        body=self.rfile.read(int(self.headers.get('Content-Length',0)))
        if self.path=='/v1/terminals':
            source=json.loads(body);data=json.dumps({**source,'status':'registered'}).encode()
            self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        else:
            self.send_response(404);self.send_header('Content-Length','0');self.end_headers()
print('Isolated public-audio fixture on 127.0.0.1:18767',flush=True)
HTTPServer(('127.0.0.1',18767),Handler).serve_forever()
