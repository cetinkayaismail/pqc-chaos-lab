#!/bin/bash

# Edge Router Setup
# Applies NAT (Masquerading) and handles Chaos Engineering (tc netem)

# Enable NAT
iptables -t nat -A POSTROUTING -o firewall-net -j MASQUERADE

# We will run a small telemetry server here to allow benchmark.py to inject Chaos
cat << 'EOF' > router_api.py
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse
import os

class ChaosHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/set_chaos':
            query = urllib.parse.parse_qs(parsed.query)
            loss = query.get('loss', ['0'])[0]
            
            # Reset tc
            os.system('tc qdisc del dev eth0 root 2>/dev/null')
            os.system('tc qdisc del dev eth1 root 2>/dev/null')
            
            if loss != '0':
                # Apply 50ms delay and X% packet loss
                os.system(f'tc qdisc add dev eth1 root netem delay 50ms loss {loss}%')
            
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Chaos configured on Edge Router")
            return
            
        self.send_response(404)
        self.end_headers()

HTTPServer(('0.0.0.0', 8080), ChaosHandler).serve_forever()
EOF

python3 router_api.py
