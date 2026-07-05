import socket
import struct
import time
import oqs
import csv
import urllib.request
import json
import os
import concurrent.futures
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend

SERVER_IP = '192.168.223.100' # Points to HAProxy Load Balancer
RSA_PORT = 5000
PQC_PORT = 5001
PQC_SIG_PORT = 5002
ROUTER_URL = 'http://192.168.221.254:8080' # Edge router handles chaos
FIREWALL_URL = 'http://192.168.222.100:8080' # Firewall provides telemetry

PHASES = [0, 5] # Packet loss percentages
CONCURRENCIES = [100, 500, 2000]

def set_chaos(loss_percent):
    print(f"Setting Edge Router chaos to {loss_percent}% packet loss + 50ms delay...")
    try:
        with urllib.request.urlopen(f"{ROUTER_URL}/set_chaos?loss={loss_percent}", timeout=5) as response:
            print(response.read().decode())
    except Exception as e:
        print(f"Failed to set chaos: {e}")
    time.sleep(2)

def get_firewall_telemetry():
    try:
        with urllib.request.urlopen(f"{FIREWALL_URL}/metrics", timeout=1) as response:
            data = json.loads(response.read().decode())
            return data.get('cpu_percent', 0.0), data.get('ram_mb', 0.0)
    except Exception:
        return 0.0, 0.0

def run_rsa_handshake():
    start_time = time.perf_counter()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(120.0)
        s.connect((SERVER_IP, RSA_PORT))
        size = struct.unpack('>I', s.recv(4))[0]
        pk_bytes = b''
        while len(pk_bytes) < size: pk_bytes += s.recv(size - len(pk_bytes))
        public_key = serialization.load_pem_public_key(pk_bytes, backend=default_backend())
        secret = os.urandom(32)
        ciphertext = public_key.encrypt(secret, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        s.sendall(struct.pack('>I', len(ciphertext)))
        s.sendall(ciphertext)
        ack = s.recv(2)
        s.close()
        return ["RSA-3072", "SUCCESS", (time.perf_counter() - start_time) * 1000, size + len(ciphertext)]
    except Exception as e:
        return ["RSA-3072", f"FAILED ({type(e).__name__})", (time.perf_counter() - start_time) * 1000, 0]

def run_pqc_handshake():
    start_time = time.perf_counter()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(120.0)
        s.connect((SERVER_IP, PQC_PORT))
        size = struct.unpack('>I', s.recv(4))[0]
        pk_bytes = b''
        while len(pk_bytes) < size: pk_bytes += s.recv(size - len(pk_bytes))
        with oqs.KeyEncapsulation('ML-KEM-768') as kem:
            ciphertext, _ = kem.encap_secret(pk_bytes)
            s.sendall(struct.pack('>I', len(ciphertext)))
            s.sendall(ciphertext)
            ack = s.recv(2)
        s.close()
        return ["ML-KEM-768", "SUCCESS", (time.perf_counter() - start_time) * 1000, size + len(ciphertext)]
    except Exception as e:
        return ["ML-KEM-768", f"FAILED ({type(e).__name__})", (time.perf_counter() - start_time) * 1000, 0]

def run_pqcsig_handshake():
    start_time = time.perf_counter()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(120.0)
        s.connect((SERVER_IP, PQC_SIG_PORT))
        size = struct.unpack('>I', s.recv(4))[0]
        pk_bytes = b''
        while len(pk_bytes) < size: pk_bytes += s.recv(size - len(pk_bytes))
        size = struct.unpack('>I', s.recv(4))[0]
        sig_bytes = b''
        while len(sig_bytes) < size: sig_bytes += s.recv(size - len(sig_bytes))
        size = struct.unpack('>I', s.recv(4))[0]
        msg_bytes = b''
        while len(msg_bytes) < size: msg_bytes += s.recv(size - len(msg_bytes))
        with oqs.Signature('ML-DSA-65') as signer:
            is_valid = signer.verify(msg_bytes, sig_bytes, pk_bytes)
            if is_valid:
                s.sendall(b'OK')
        s.close()
        return ["ML-DSA-65", "SUCCESS", (time.perf_counter() - start_time) * 1000, len(pk_bytes) + len(sig_bytes) + len(msg_bytes)]
    except Exception as e:
        return ["ML-DSA-65", f"FAILED ({type(e).__name__})", (time.perf_counter() - start_time) * 1000, 0]

def execute_concurrent(func, name, loss_pct, concurrency):
    print(f"[{loss_pct}% Loss | {concurrency} Conn] Starting {name} Handshakes...")
    results = []
    cpu_measurements = []
    ram_measurements = []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(func) for _ in range(concurrency)]
        
        # Poll telemetry while test runs
        for _ in range(100):
            cpu, ram = get_firewall_telemetry()
            cpu_measurements.append(cpu)
            ram_measurements.append(ram)
            if all(f.done() for f in futures):
                break
            time.sleep(0.1)
            
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            avg_cpu = sum(cpu_measurements) / len(cpu_measurements) if cpu_measurements else 0.0
            peak_ram = max(ram_measurements) if ram_measurements else 0.0
            
            res.insert(0, f"{loss_pct}%")
            res.insert(1, concurrency)
            res.append(avg_cpu)
            res.append(peak_ram)
            results.append(res)
    return results

def main():
    print("Waiting for Ultimate Datacenter topology to initialize...")
    time.sleep(10)
    
    all_results = []
    
    for loss in PHASES:
        set_chaos(loss)
        for concurrency in CONCURRENCIES:
            all_results.extend(execute_concurrent(run_rsa_handshake, "RSA-3072", loss, concurrency))
            all_results.extend(execute_concurrent(run_pqc_handshake, "ML-KEM-768", loss, concurrency))
            all_results.extend(execute_concurrent(run_pqcsig_handshake, "ML-DSA-65", loss, concurrency))
        
    print("Writing high-fidelity results to benchmark_results.csv...")
    with open('benchmark_results.csv', 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Packet_Loss", "Concurrency", "Algorithm", "Status", "Duration_ms", "Network_Bytes", "Firewall_Avg_CPU", "Firewall_Peak_RAM_MB"])
        writer.writerows(all_results)
        
    print("Benchmarking complete!")

if __name__ == '__main__':
    main()
