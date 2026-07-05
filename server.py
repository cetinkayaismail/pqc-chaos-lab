import socket
import threading
import struct
import oqs
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend

BIND_IP = '0.0.0.0'
RSA_PORT = 5000
PQC_PORT = 5001
PQC_SIG_PORT = 5002

private_key = rsa.generate_private_key(public_exponent=65537, key_size=3072, backend=default_backend())
public_key = private_key.public_key()
rsa_pub_bytes = public_key.public_bytes(encoding=serialization.Encoding.PEM, format=serialization.PublicFormat.SubjectPublicKeyInfo)

def handle_rsa_client(conn, addr):
    try:
        conn.sendall(struct.pack('>I', len(rsa_pub_bytes)))
        conn.sendall(rsa_pub_bytes)
        
        size_data = conn.recv(4)
        if not size_data: return
        size = struct.unpack('>I', size_data)[0]
        
        ciphertext = b''
        while len(ciphertext) < size:
            ciphertext += conn.recv(size - len(ciphertext))
            
        shared_secret = private_key.decrypt(ciphertext, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        conn.sendall(b'OK')
    except Exception as e:
        pass
    finally:
        conn.close()

def handle_pqc_client(conn, addr):
    try:
        with oqs.KeyEncapsulation('ML-KEM-768') as kem:
            pqc_pub_key = kem.generate_keypair()
            conn.sendall(struct.pack('>I', len(pqc_pub_key)))
            conn.sendall(pqc_pub_key)
            
            size_data = conn.recv(4)
            if not size_data: return
            size = struct.unpack('>I', size_data)[0]
            
            ciphertext = b''
            while len(ciphertext) < size:
                ciphertext += conn.recv(size - len(ciphertext))
                
            shared_secret = kem.decap_secret(ciphertext)
            conn.sendall(b'OK')
    except Exception as e:
        pass
    finally:
        conn.close()

def handle_pqcsig_client(conn, addr):
    try:
        with oqs.Signature('ML-DSA-65') as signer:
            pqc_sig_pub_key = signer.generate_keypair()
            message = b"Server Authentication Message"
            signature = signer.sign(message)
            
            conn.sendall(struct.pack('>I', len(pqc_sig_pub_key)))
            conn.sendall(pqc_sig_pub_key)
            
            conn.sendall(struct.pack('>I', len(signature)))
            conn.sendall(signature)
            
            conn.sendall(struct.pack('>I', len(message)))
            conn.sendall(message)
            
            ack = conn.recv(2)
    except Exception as e:
        pass
    finally:
        conn.close()

def create_server(port, handler):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((BIND_IP, port))
    s.listen(5000) # Increased queue for concurrency stress test
    print(f"Listening on {BIND_IP}:{port}")
    while True:
        conn, addr = s.accept()
        threading.Thread(target=handler, args=(conn, addr)).start()

if __name__ == '__main__':
    threading.Thread(target=create_server, args=(RSA_PORT, handle_rsa_client)).start()
    threading.Thread(target=create_server, args=(PQC_PORT, handle_pqc_client)).start()
    threading.Thread(target=create_server, args=(PQC_SIG_PORT, handle_pqcsig_client)).start()
