# CloudPulse — End-to-End DevSecOps & GitOps Platform

A production-style **DevSecOps & GitOps reference project** demonstrating CI/CD automation, Shift-Left security scanning, containerization, Kubernetes orchestration with Helm, GitOps continuous delivery with ArgoCD, Infrastructure as Code with Terraform, and full observability with Prometheus & Grafana.

---

## Architecture & CI/CD Flow

```mermaid
flowchart LR
    Dev[Developer Push / PR] --> GitHub[GitHub Repository]
    GitHub -->|Webhook| Jenkins[Jenkins CI Pipeline]
    GitHub -->|PR Check| GHA[GitHub Actions]

    subgraph CI["CI & DevSecOps Gates"]
        Jenkins --> Test[Flake8 + Pytest + Coverage]
        Test --> Sonar[SonarQube Quality Gate]
        Sonar --> TrivyFS[Trivy FS Scan]
        TrivyFS --> Build[Docker Multi-Stage Build]
        Build --> TrivyImg[Trivy Image CVE Gate]
        TrivyImg --> Push[Push to Docker Registry / ECR]
    end

    Push --> HelmDeploy[Helm --atomic Deploy / GitOps Update]
    HelmDeploy --> K8s

    subgraph K8s["Kubernetes Cluster (Kind / EKS)"]
        Ingress[NGINX Ingress] --> FE[Frontend Nginx Non-Root]
        Ingress --> BE[Backend FastAPI + HPA]
        BE -->|NetworkPolicy Restricted| Redis[(Redis Cache)]
    end

    ArgoCD[ArgoCD GitOps Controller] -.->|Auto-Sync & Self-Heal| K8s
    Prom[Prometheus] -->|Scrape /metrics| BE
    Grafana[Grafana Dashboards] --> Prom
```

---

## Tech Stack

| Layer | Tools & Practices Implemented |
| :--- | :--- |
| **Application** | Python FastAPI backend (`/api/health`, `/api/ready`, `/metrics`), Nginx frontend, Redis |
| **Version Control & CI** | Git/GitHub, Declarative `Jenkinsfile`, GitHub Actions (`.github/workflows/ci-verify.yml`) |
| **Code Quality & Security** | `flake8`, `pytest` + JUnit/Coverage XML, **SonarQube** SAST, **Trivy** FS & Image scanning |
| **Containers** | Multi-stage `Dockerfile`, unprivileged non-root users (`10001` & `101`), `HEALTHCHECK` |
| **Orchestration** | **Kubernetes** + **Helm 3** (Probes, `HPA`, `NetworkPolicy`, `readOnlyRootFilesystem`) |
| **GitOps CD** | **ArgoCD** `Application` with automated sync, pruning, and self-healing |
| **IaC** | **Terraform** (AWS VPC, Managed EKS cluster, ECR with immutable tags & scan-on-push) |
| **Observability** | **Prometheus** scraping custom request/latency/service metrics + **Grafana** dashboard |

---

## Repository Structure

```text
cloudpulse-devsecops/
├── app/
│   ├── backend/                # FastAPI microservice + pytest suite + multi-stage Dockerfile
│   └── frontend/               # SRE status dashboard + unprivileged Nginx Dockerfile
├── helm/cloudpulse/            # Parameterized Helm chart (Deployments, HPA, NetworkPolicy, Ingress)
├── argocd/application.yaml     # ArgoCD GitOps application manifest
├── terraform/                  # Modular AWS VPC, EKS, and ECR IaC
├── monitoring/                 # Prometheus scrape config + Grafana provisioning & dashboard JSON
├── infra/
│   ├── local-lab/              # Docker Compose stack (App + Redis + Prometheus + Grafana)
│   └── ci-tools/               # Docker Compose for Jenkins (with Docker/Trivy/Helm) + SonarQube
├── docs/INTERVIEW_GUIDE.md     # Interview talking points & failure/rollback demo runbook
├── Jenkinsfile                 # End-to-end declarative DevSecOps pipeline
└── sonar-project.properties    # SonarQube scanner configuration
```

---

## Quick Start Guide (Run It Yourself)

### Option 1: Local App + Observability Lab (5 Minutes)
Spin up the Frontend, Backend, Redis, Prometheus, and Grafana locally:

```bash
cd infra/local-lab
docker compose up -d --build
```
- **Frontend UI:** http://localhost:8080
- **Backend Swagger Docs:** http://localhost:8000/docs
- **Prometheus:** http://localhost:9090
- **Grafana:** http://localhost:3000 (user: `admin`, password: `changeme-local`)

### Option 2: Run Jenkins + SonarQube CI Lab
```bash
cd infra/ci-tools
docker compose up -d --build
```
- **Jenkins:** http://localhost:8081 (fetch initial password with `docker exec devsecops-jenkins cat /var/jenkins_home/secrets/initialAdminPassword`)
- **SonarQube:** http://localhost:9000 (`admin` / `admin`)

Create a **Pipeline** job in Jenkins pointing to this Git repository and `Jenkinsfile`.

### Option 3: Deploy to Local Kubernetes (`kind` or `minikube`) with Helm
```bash
# 1. Build images locally
docker build -t cloudpulse-backend:latest app/backend
docker build -t cloudpulse-frontend:latest app/frontend

# 2. Load images into kind (if using kind)
kind load docker-image cloudpulse-backend:latest
kind load docker-image cloudpulse-frontend:latest

# 3. Install via Helm
helm lint helm/cloudpulse
helm upgrade --install cloudpulse helm/cloudpulse -n cloudpulse --create-namespace --atomic

# 4. Verify pods and port-forward
kubectl get pods -n cloudpulse
kubectl port-forward svc/cloudpulse-frontend 8080:80 -n cloudpulse
```

### Option 4: Provision AWS EKS with Terraform
```bash
cd terraform
terraform init
terraform plan -var="environment=dev"
# terraform apply -var="environment=dev"   # Note: incurs AWS charges; run terraform destroy after demo
```

---

## Key DevSecOps Best Practices Demonstrated
1. **Least-Privilege Containers:** Both backend (`UID 10001`) and frontend (`UID 101`) run as non-root users with dropped Linux capabilities and `readOnlyRootFilesystem: true` on the API container.
2. **Shift-Left Security:** Vulnerabilities are caught at the filesystem and image build stages via Trivy (`--exit-code 1` on `CRITICAL` CVEs) and SonarQube Quality Gates before reaching Kubernetes.
3. **Zero-Downtime & Safe Rollbacks:** Backend Deployment uses `maxUnavailable: 0`, liveness/readiness probes, and Helm `--atomic` so failed releases automatically roll back.
4. **Network Isolation:** Kubernetes `NetworkPolicy` restricts Redis port `6379` ingress exclusively to pods matching `app.kubernetes.io/component: backend`.
