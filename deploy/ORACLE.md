# Deploy on Oracle Cloud Always Free

This guide runs the React frontend, FastAPI/WebSocket backend, and a Cloudflare quick tunnel on one Ubuntu ARM64 VM. The tunnel gives the app an HTTPS URL without opening public web ports or buying a domain.

## What this setup uses

- Oracle Cloud Infrastructure (OCI) Ampere A1 Flex VM, Ubuntu ARM64, configured for the Always Free allowance of 2 OCPUs and 12 GB RAM.
- Docker Compose to build and run the app.
- Cloudflare Quick Tunnel to publish the frontend and /ws WebSocket endpoint on one temporary HTTPS URL.
- A Docker volume to keep downloaded Whisper and retrieval model weights across container restarts.

The app will still run on the VM continuously, but OCI may reclaim Always Free instances it considers idle. Oracle region capacity can also prevent VM creation. Quick Tunnel URLs are temporary and can change after the tunnel container restarts.

## 1. Create the Oracle VM

1. Sign up for an Oracle Cloud Free Tier account and select your home region carefully. A phone number and payment card may be required for account verification. Oracle says the card is not charged unless you upgrade, and Always Free eligibility is limited to the stated resource caps.
2. In the OCI Console, open **Compute → Instances → Create instance**.
3. Give it a name such as **voice-rag-demo**.
4. Select an Ubuntu 22.04 or 24.04 ARM64 image marked **Always Free Eligible**.
5. Select **VM.Standard.A1.Flex**, then configure **2 OCPUs** and **12 GB memory**. Keep the boot volume within the Always Free storage allowance.
6. In Networking, use a public subnet and assign a public IPv4 address.
7. Add or create an SSH key pair. Download and keep the private key somewhere safe; OCI will not let you download it again.
8. Create the instance and wait until its state is **Running**. Copy its public IPv4 address.

If OCI reports **Out of host capacity**, try another availability domain in your home region or retry later. Do not switch to a paid shape.

## 2. Allow SSH and connect

In the VM's subnet security list or network security group, allow inbound TCP port **22** from your current public IP. The deployment does not need inbound ports 80 or 443 because cloudflared makes an outbound connection.

From Windows PowerShell, connect with the key and address you saved:

~~~powershell
ssh -i "$HOME\Downloads\oracle-ssh-key.key" ubuntu@YOUR_VM_PUBLIC_IP
~~~

Replace the example key path and **YOUR_VM_PUBLIC_IP**. Accept the host-key prompt the first time.

## 3. Install Docker and Compose

Run these commands in the SSH session on Ubuntu. They configure Docker's official APT repository and install Docker Engine plus the Compose plugin:

~~~bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

. /etc/os-release
echo "Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc" | sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo docker run hello-world
sudo docker compose version
~~~

## 4. Build and start the app

Clone the public repository and start the services:

~~~bash
git clone https://github.com/Jasleen-05/Zero-Latency-Voice-RAG-for-Technical-Manuals.git
cd Zero-Latency-Voice-RAG-for-Technical-Manuals
sudo docker compose up -d --build
~~~

The first build installs Python and JavaScript dependencies. The first backend start downloads Whisper, the embedding model, and the reranker model; wait for that initial download before opening the app. The models are stored in the huggingface_cache volume and are kept when the containers restart.

Follow backend startup:

~~~bash
sudo docker compose logs -f api
~~~

When it finishes loading, press **Ctrl+C** to stop following logs (the services keep running). Then get the temporary public URL:

~~~bash
sudo docker compose logs tunnel --tail=100
~~~

Open the **https://...trycloudflare.com** address printed by cloudflared. Allow microphone access in the browser and start a voice session. The page and WebSocket use the same URL, so you do not need to enter a separate backend address.

## 5. Manage the deployment

~~~bash
# See service status
sudo docker compose ps

# Follow backend logs
sudo docker compose logs -f api

# Show the tunnel URL again
sudo docker compose logs tunnel --tail=100

# Pull the latest GitHub changes, rebuild, and restart
git pull
sudo docker compose up -d --build

# Stop the app
sudo docker compose down

# Start it again
sudo docker compose up -d
~~~

A Quick Tunnel address belongs to the current cloudflared process. After the tunnel restarts, check its logs again because Cloudflare may assign a different URL.

## Notes

- OCI Always Free A1 provides up to 2 OCPUs and 12 GB RAM for the eligible tenancy. The account signup may request a card for verification. Keep the VM and storage inside Always Free limits and do not upgrade the tenancy if you want to avoid paid usage.
- Oracle can reclaim Always Free VMs that meet its idle-instance conditions. This is a free demo host, so it does not have a guaranteed uptime.
- A Quick Tunnel URL is temporary. Anyone who has the URL can open the app; this project does not add user sign-in.
- CPU transcription and retrieval may respond more slowly than a paid GPU or speech-recognition API. Keeping the Whisper model at **small** prioritizes transcription accuracy over speed. To try a faster, lower-memory model, change WHISPER_MODEL_SIZE in docker-compose.yml from **small** to **base**, then run sudo docker compose up -d --build.
- If a command fails, inspect the service logs with sudo docker compose logs --tail=200 api web tunnel.
