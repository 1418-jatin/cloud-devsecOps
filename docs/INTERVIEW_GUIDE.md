# DevOps Interview Guide — How to Present CloudPulse

Use this guide when explaining **CloudPulse** to hiring panels.

## 1. 60-Second Elevator Pitch
> "I built **CloudPulse**, an end-to-end DevSecOps microservices platform consisting of a Python FastAPI API, an Nginx frontend, and Redis. Every commit triggers a declarative **Jenkins** pipeline that runs linting and `pytest` unit tests, **SonarQube** static analysis, **Trivy** filesystem and container CVE scans, builds hardened non-root multi-stage Docker images tagged by Git SHA, and deploys to **Kubernetes** via **Helm** with `--atomic` rollback protection and **ArgoCD** GitOps reconciliation. Observability is handled via **Prometheus** custom metrics and **Grafana** dashboards, with **Terraform** modules defining the AWS VPC, EKS, and ECR infrastructure."

---

## 2. Common Interview Questions & Strong Answers

### Q1: Why use multi-stage Docker builds and non-root users?
- **Multi-stage builds** strip build tools (`pip` cache, compilers, test suites) from the final runtime image, shrinking attack surface and image size.
- Running as `USER 10001:10001` alongside Kubernetes `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, and `capabilities.drop: ["ALL"]` prevents container breakout from gaining root privileges on the host node.

### Q2: How do you prevent a broken release from causing downtime?
1. **Readiness probe (`/api/ready`)** prevents Kubernetes Service endpoints from routing traffic until the pod is ready.
2. **`RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`)** ensures old pods stay up until new pods pass readiness checks.
3. **Helm `--atomic`** automatically rolls back the release if pods fail to become healthy within `--timeout`.

### Q3: Why combine Jenkins (CI) with ArgoCD (CD)?
- **Jenkins** excels at imperative CI tasks: running tests, SonarQube scans, Trivy security gates, and building/pushing immutable images tagged with Git commit SHAs.
- **ArgoCD** implements pull-based **GitOps**: the cluster doesn't expose admin kubeconfig credentials to CI, and ArgoCD continuously detects and self-heals configuration drift (`selfHeal: true`).

### Q4: How did you secure service-to-service communication inside Kubernetes?
- A Kubernetes **`NetworkPolicy`** (`templates/networkpolicy.yaml`) ensures only pods labeled `app.kubernetes.io/component: backend` in the release can connect to Redis on TCP `6379`.

---

## 3. Hands-On Demos to Practice Before Your Interview
1. **Break the Pipeline Intentionally:** Introduce a failing unit test or lint error, push to a branch, and observe Jenkins/GitHub Actions block the build before Docker push.
2. **Rollback Demo:** Deploy a release via Helm, then run `helm history cloudpulse -n cloudpulse` and `helm rollback cloudpulse 1 -n cloudpulse`.
3. **Load & HPA Demo:** Trigger traffic against `/api/services` and watch `kubectl get hpa -n cloudpulse -w` scale replicas.
