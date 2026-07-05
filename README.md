# The Post-Quantum Cryptography (PQC) Paradox: The Great Resource Shift

![Status](https://img.shields.io/badge/Status-Complete-success)
![Docker](https://img.shields.io/badge/Docker-Enabled-blue)
![Python](https://img.shields.io/badge/Python-3.x-yellow)
![Algorithms](https://img.shields.io/badge/Algorithms-RSA%20%7C%20ML--KEM%20%7C%20ML--DSA-purple)

## Overview

With the release of NIST's Post-Quantum Cryptography (PQC) standards (FIPS 203 & 204), the industry is lookin for the ways  to adopt Quantum-safe encryption. However, this transition hides many network infrastructure shortcomings.

This repository contains an advanced **Datacenter Simulation Lab** designed to test the resilience of PQC algorithms (ML-KEM, ML-DSA) against traditional RSA under some severe network conditions and High-Concurrency Enterprise Loads like a black firday sale.

**The Key Finding:** PQC completely solves heavy cpu overhead issues due to its shockingly lightweight Lattice mathematics. However, due to its massive payload sizes that can be up to 5,000 bytes per signature , it  guarantees   IP Fragmentations. This drastically changes the enterprise bottleneck from CPU Capacity to **RAM and State Table Exhaustion**, resulting Buffer Bloats on Load Balancers and OOM (Out of Memory) crashes on Firewalls during traffic peaks.

---

## 5-Tier Datacenter Architecture

The lab is orchestrated using Docker Compose to simulate a remotely realistic, multi-hop enterprise backbone:

```mermaid
flowchart TD
    classDef attacker fill:#ffcccc,stroke:#ff0000,stroke-width:2px;
    classDef router fill:#ffe6cc,stroke:#ff9900,stroke-width:2px;
    classDef firewall fill:#e6ccff,stroke:#9900cc,stroke-width:2px;
    classDef lb fill:#cce5ff,stroke:#0066cc,stroke-width:2px;
    classDef server fill:#ccffcc,stroke:#00cc00,stroke-width:2px;
    classDef switch fill:#f9f9f9,stroke:#666666,stroke-dasharray: 5 5,stroke-width:2px;

    Client["pqc-client<br/>(User Traffic)<br/>IP: 192.168.221.10"]:::attacker
    SW1[["Access Switch<br/>(access-net-v3)<br/>Subnet: 192.168.221.0/24"]]:::switch
    Router["pqc-edge-router<br/>(NAT Gateway + Chaos Engine)<br/>IP: 192.168.221.254 / 222.254"]:::router
    SW2[["Distribution Switch<br/>(firewall-net-v3)<br/>Subnet: 192.168.222.0/24"]]:::switch
    Firewall["pqc-firewall<br/>(Stateful DPI + Telemetry)<br/>IP: 192.168.222.100 / 223.254"]:::firewall
    SW3[["Load Balancer Switch<br/>(lb-net-v3)<br/>Subnet: 192.168.223.0/24"]]:::switch
    LB["pqc-loadbalancer<br/>(HAProxy TCP Buffer)<br/>IP: 192.168.223.100 / 224.254"]:::lb
    SW4[["Core Switch<br/>(datacenter-net-v3)<br/>Subnet: 192.168.224.0/24"]]:::switch
    Server["pqc-server<br/>(RSA & PQC Targets)<br/>IP: 192.168.224.10"]:::server

    Client --> SW1
    SW1 -->|"Traffic Spike & Degradation"| Router
    Router --> SW2
    SW2 -->|"Fragment Reassembly"| Firewall
    Firewall --> SW3
    SW3 -->|"TCP Buffering"| LB
    LB --> SW4
    SW4 --> Server

    note1["Quantum Packets Fragmented <br/>(IP Fragmentation)"]
    note2["Firewall RAM Depleted <br/>(State Table Exhaustion)"]
    
    SW2 -.-> note1
    Firewall -.-> note2
```

---

## Benchmark Methodology: How We Measure

The accuracy of results in  this lab relies on strict isolation and hight trust measurement hooks integrated directly into the network layers. The benchmark matrix evaluates 3 Algorithms (RSA-3072, ML-KEM-768, ML-DSA-65) across 3 Load Levels (100, 500, 2000 concurrent requests) and 2 Packet Loss scenarios (0%, 5%). 

Here is a explanation to clear exactly how the metrics are captured:

### 1. CPU & RAM Telemetry (The Firewall)
To prove the shift from CPU to RAM exhaustion, we must measure the exact hardware toll on the network infrastructure. 
* A lightweight Python HTTP server runs stealthily inside the **`pqc-firewall`** container.
* As the load hits, the `pqc-client` sends an API request to the Firewall every 100 milliseconds to poll `psutil.cpu_percent()` and `psutil.virtual_memory().used`.
* The script collects these real time snapshots to calculate the **Average CPU (%)** consumed by Deep Packet Inspection tasks (DPI) and the **Peak RAM (MB)** consumed by State Table tracking and IP Fragment reassembly tasks.

### 2. Latency & Jitter (The Client)
* Each thread in the `pqc-client` uses `time.perf_counter()` to track the exact microsecond the TCP handshake begins until the final payload bytes are successfully received and validated.
* The client aggregates thousands of data points to calculate the **p50 (Median)** and **p99 (Extreme)** latencies, filtering out minor outliers while revealing the true user experience under stress.

### 3. Chaos Engineering (The Router)
* Artificial network degradation is not simulated in the code; it is enforced at the Linux kernel level (This make the results more realistic ).
* The `pqc-client` triggers a REST API on the **`pqc-edge-router`**, which executes `tc netem` (Traffic Control Network Emulator) commands directly on the router's `eth1` interface.
* This strictly drops 5% of packets at the physical routing layer, guaranteeing authentic TCP retransmissions and timeouts. This test is especially very important for post quantum algorithms since they require re-transmissions after one fragment in lost .

---

## How to Run the Lab

### 1. Prerequisites
* Linux Environment (Recommended)
* Docker & Docker Compose
* Python 3

### 2. Deployment
Clone the repository and launch the 5-tier environment:
```bash
# Bring up the entire Datacenter Architecture
sudo docker-compose up --build
```

### 3. Execution
Once deployed, the `pqc-client` container will automatically start executing the benchmark matrix. Once completed, a file named `benchmark_results.csv` will be generated inside the project directory, containing the raw telemetry (Duration, Network Bytes, Avg CPU, Peak RAM) for every algorithm and concurrency level.

---

## Key Discoveries & Architectural Fixes

### 1. The CPU Miracle
Under a 2,000 connection load, RSA pushed Firewall CPUs up  to nearly 21%, while PQC (ML-DSA) consumed only up to  nearly 3%. The Lattice math behind PQC is incredibly optimized and fast. Servers will no longer has to worry bottleneck at the CPU layer.

### 2. Buffer Bloat & RAM Crisis
PQC payloads that is more 5,000+ bytes fragmented the network. To track and buffer these fragments, the Stateful Firewall and HAProxy Load Balancer consumed an extra **~270 MB of RAM** for just 2,000 connections compared to RSA. In a 200,000-connection enterprise peak, this guarantees State Table Exhaustion and network crashes.

### 3. The Double Penalty of RSA
At 5% packet loss, RSA experienced worse extreme latency (p99 = 2.2 seconds) than ML-KEM (p99 = 1.5 seconds) because RSA packets waited in a CPU Compute Queue time after surviving the Network Delay, whereas ML-KEM bypassed compute queues entirely.

### How to Prepare (The Fixes)
To prevent the Resource Shift from crippling your datacenter, network engineers must execute three architectural updates:
1. **Enable Jumbo Frames (MTU 9000):** Upgrade internal switches to support MTU 9000. This allows entire ML-DSA signatures to travel in a single packet, eliminating fragmentation and the memory overhead of reassembly. I know that this will cause thousand of annoying problems in systems since there is legit resons that MTU values are limited with value of 1500 . We will need to choose between fragmentation problems and mtu problems at this point 
2. **Audit Stateful Firewall Memory:** Upgrade hardware RAM limits (e.g., on Palo Alto or Fortinet devices) to accommodate a 5x increase in State-Table (Conntrack) size.
3. **Tune Load Balancer Buffers:** Increase default buffer size configurations in Nginx and HAProxy to handle "Payload Obesity" without forcefully dropping connections.

---

## License & Contact
This lab was built to raise awareness among Enterprise Architects and Network Engineers regarding the physical toll of Quantum Cryptography. Feel free to fork, modify, and test your own hardware limits.

*Prepared for CTOs and Infrastructure Engineering teams.*
