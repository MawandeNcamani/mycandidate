# Architecture Diagram Instructions

## Exporting the Diagram to PNG

The architecture diagram source file is provided as `architecture-eks.drawio`. To export it as a PNG:

1. **Open the diagram**:
   - Go to https://app.diagrams.net/ (or use the desktop app)
   - Open `architecture-eks.drawio`

2. **Export to PNG**:
   - Click `File` → `Export as` → `PNG`
   - Set resolution to **300 DPI** for high quality
   - Enable **Transparent background** (optional)
   - Click **Export**
   - Save as `architecture-eks.png` in the `docs/` directory

3. **Alternative formats**:
   - **PDF**: `File` → `Export as` → `PDF` (good for documentation)
   - **SVG**: `File` → `Export as` → `SVG` (scalable vector format)

## Diagram Components

The diagram includes:

- **Internet** - External traffic source
- **AWS WAF** - Web Application Firewall for security
- **Application Load Balancer (ALB)** - Traffic distribution and TLS termination
- **EKS Cluster** - Kubernetes cluster with:
  - Public subnet (AZ-1) with ALB Ingress Controller
  - Private subnets (AZ-1, AZ-2, AZ-3) with application deployments
  - Redis (ElastiCache) in private subnet
- **RDS PostgreSQL** - Multi-AZ database with read replicas
- **Supporting Services** - Secrets Manager, KMS, CloudWatch, ECR, S3

## Customization

Feel free to customize the diagram:
- Add more detail to specific components
- Include additional services (e.g., monitoring, CI/CD)
- Adjust colors and styling to match your organization's standards
- Add annotations or callouts for important details
