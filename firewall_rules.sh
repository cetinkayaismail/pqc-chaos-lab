#!/bin/bash

# DPI Simulation (Heavy String Matching) to force stateful inspection and fragment reassembly
iptables -A FORWARD -m string --string "MALICIOUS_PAYLOAD_SIGNATURE_999" --algo bm -j ACCEPT
iptables -A FORWARD -m string --string "MALICIOUS_PAYLOAD_SIGNATURE_888" --algo kmp -j ACCEPT
iptables -A FORWARD -m string --string "MALICIOUS_PAYLOAD_SIGNATURE_777" --algo bm -j ACCEPT

# Telemetry Server to monitor CPU and RAM exhaustion
cat << 'EOF' > telemetry_server.py
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import psutil

class TelemetryHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/metrics':
            metrics = {
                "cpu_percent": psutil.cpu_percent(interval=0.1),
                "ram_mb": psutil.virtual_memory().used / (1024 * 1024)
            }
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(metrics).encode())
            return
        self.send_response(404)
        self.end_headers()

HTTPServer(('0.0.0.0', 8080), TelemetryHandler).serve_forever()
EOF

python3 telemetry_server.py
