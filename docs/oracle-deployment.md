# Oracle Cloud deployment
Target ARM64 Ubuntu on an eligible Always Free instance, subject to current quotas and availability. No resources provisioned yet.
Install Docker Engine and Compose from their official Ubuntu instructions. Clone this repository, then run:
```sh
docker compose up -d --build
docker compose ps
```
Dashboard is bound to loopback only. Access via SSH tunnel:
```sh
ssh -L 8501:127.0.0.1:8501 ubuntu@SERVER_IP
```
Open http://localhost:8501. Do not expose port 8501 publicly. Configure authenticated HTTPS before public access. Named volume persists data across ordinary container restarts; do not use compose down -v. Back up the volume separately. Backend service will be added once implemented; no placeholder worker or runner monitor. Verify free eligibility before provisioning.
