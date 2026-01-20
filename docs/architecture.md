# AWS EKS Architecture for MyCandidate

## Overview

This document describes the production architecture for deploying the MyCandidate application on Amazon EKS (Elastic Kubernetes Service). The architecture is designed for high availability, scalability, security, and operational excellence.

## Architecture Diagram

The architecture diagram (`architecture-eks.drawio` and `architecture-eks.png`) illustrates the complete infrastructure. Below is a text-based representation:

```
┌─────────────────────────────────────────────────────────────────┐
│                         Internet                                │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AWS WAF (Web Application Firewall)           │
│              - DDoS Protection                                  │
│              - OWASP Top 10 Protection                         │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              Application Load Balancer (ALB)                    │
│              - TLS Termination (ACM Certificate)               │
│              - Health Checks                                    │
│              - SSL/TLS 1.2+ Only                                │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    EKS Cluster                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Public Subnet (AZ-1)                                    │  │
│  │  ┌────────────────────────────────────────────────────┐ │  │
│  │  │  ALB Ingress Controller                             │ │  │
│  │  │  - AWS Load Balancer Controller                     │ │  │
│  │  └────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Private Subnet (AZ-1)                                  │  │
│  │  ┌────────────────────────────────────────────────────┐ │  │
│  │  │  MyCandidate Deployment                            │ │  │
│  │  │  - Replicas: 3-10 (HPA)                            │ │  │
│  │  │  - Resource Limits: 512Mi-1Gi CPU, 256Mi-512Mi RAM│ │  │
│  │  └────────────────────────────────────────────────────┘ │  │
│  │  ┌────────────────────────────────────────────────────┐ │  │
│  │  │  Redis Deployment (ElastiCache)                     │ │  │
│  │  │  - Cluster Mode: Disabled                           │ │  │
│  │  │  - Multi-AZ: Enabled                                │ │  │
│  │  └────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Private Subnet (AZ-2)                                  │  │
│  │  ┌────────────────────────────────────────────────────┐ │  │
│  │  │  MyCandidate Deployment (Replica)                 │ │  │
│  │  └────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Private Subnet (AZ-3)                                  │  │
│  │  ┌────────────────────────────────────────────────────┐ │  │
│  │  │  MyCandidate Deployment (Replica)                 │ │  │
│  │  └────────────────────────────────────────────────────┘ │  │
│  └──────────────────────────────────────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              RDS PostgreSQL (Multi-AZ)                         │
│  - Instance Class: db.t3.medium (dev) / db.r5.large (prod)     │
│  - Storage: 100GB GP3 SSD (Auto-scaling enabled)                │
│  - Backup: 7-day retention, automated snapshots                │
│  - Encryption: At-rest (KMS) and in-transit (SSL)              │
│  - Read Replicas: 1-2 (for production)                          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│              Supporting Services                                 │
│  - AWS Secrets Manager (Database credentials, API keys)         │
│  - AWS KMS (Encryption keys)                                    │
│  - CloudWatch (Logs, Metrics, Alarms)                           │
│  - ECR (Container Registry)                                     │
│  - S3 (Static assets, backups, logs)                            │
└─────────────────────────────────────────────────────────────────┘
```

## Networking Architecture

### VPC Design

- **VPC CIDR**: `10.0.0.0/16`
- **Public Subnets**: 3 subnets across 3 AZs (`10.0.1.0/24`, `10.0.2.0/24`, `10.0.3.0/24`)
  - Internet Gateway attached
  - ALB and NAT Gateways deployed here
- **Private Subnets**: 3 subnets across 3 AZs (`10.0.10.0/24`, `10.0.11.0/24`, `10.0.12.0/24`)
  - Application pods run here
  - Route tables configured to use NAT Gateways for outbound internet
- **Database Subnets**: 3 subnets (`10.0.20.0/24`, `10.0.21.0/24`, `10.0.22.0/24`)
  - RDS deployed in these isolated subnets
  - No direct internet access

### Security Groups

- **ALB Security Group**: Allow HTTPS (443) from internet, HTTP (80) for redirects
- **EKS Node Security Group**: Allow traffic from ALB security group on port 5000
- **RDS Security Group**: Allow PostgreSQL (5432) only from EKS node security group
- **ElastiCache Security Group**: Allow Redis (6379) only from EKS node security group

## Container Orchestration

### EKS Cluster Configuration

- **Kubernetes Version**: 1.28+
- **Node Groups**: Managed node groups (or Fargate profiles)
- **Node Instance Types**:
  - **Development**: `t3.medium` (2 vCPU, 4 GiB RAM)
  - **Production**: `t3.large` or `m5.large` (2-4 vCPU, 8-16 GiB RAM)
- **Scaling**: Cluster Autoscaler or Karpenter for automatic node scaling

### Deployment Configuration

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mycandidate-web
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      containers:
      - name: web
        image: <ECR_REPO>/mycandidate:latest
        resources:
          requests:
            cpu: 250m
            memory: 256Mi
          limits:
            cpu: 1000m
            memory: 512Mi
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: db-credentials
              key: url
        - name: REDIS_URL
          valueFrom:
            secretKeyRef:
              name: redis-credentials
              key: url
        livenessProbe:
          httpGet:
            path: /healthz
            port: 5000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /healthz
            port: 5000
          initialDelaySeconds: 10
          periodSeconds: 5
```

### Horizontal Pod Autoscaling (HPA)

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: mycandidate-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: mycandidate-web
  minReplicas: 3
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

## Scaling Considerations

### Application Scaling

1. **Horizontal Pod Autoscaling (HPA)**
   - Scale based on CPU (70% threshold) and memory (80% threshold)
   - Minimum 3 replicas for high availability
   - Maximum 10 replicas to handle traffic spikes
   - Scale-down delay: 5 minutes to prevent thrashing

2. **Cluster Autoscaling**
   - Automatically add/remove nodes based on pod scheduling requirements
   - Scale-down protection: 10 minutes grace period
   - Node group size: 2-10 nodes per AZ

3. **Load Balancer Scaling**
   - ALB automatically scales based on traffic
   - Target group health checks every 30 seconds
   - Connection draining: 300 seconds

### Database Scaling

1. **Vertical Scaling**
   - Start with `db.t3.medium` (dev) or `db.r5.large` (prod)
   - Scale up to `db.r5.xlarge` or `db.r5.2xlarge` as needed
   - Use RDS Performance Insights to identify bottlenecks

2. **Read Replicas**
   - Deploy 1-2 read replicas for read-heavy workloads
   - Use read replicas for reporting and analytics queries
   - Automatic failover to read replica if primary fails

3. **Connection Pooling**
   - Use PgBouncer or RDS Proxy for connection pooling
   - Reduce connection overhead and improve performance

### Caching Strategy

1. **Redis (ElastiCache)**
   - **Development**: `cache.t3.micro` (single node)
   - **Production**: `cache.r6g.large` (cluster mode disabled, multi-AZ)
   - Cache TTL: 24 hours for candidate data
   - Use Redis for session storage and frequently accessed data

2. **Application-Level Caching**
   - Cache candidate lookups by ward_id
   - Implement cache warming for popular wards
   - Cache invalidation on data updates

## Security Best Practices

### Network Security

1. **Private Subnets**
   - All application pods run in private subnets
   - No direct internet access from pods
   - Outbound traffic through NAT Gateways

2. **Network Policies**
   - Implement Kubernetes Network Policies to restrict pod-to-pod communication
   - Only allow necessary ingress/egress traffic
   - Deny-all by default, allow specific connections

3. **Security Groups**
   - Least-privilege principle: Only allow necessary ports
   - Separate security groups for each service tier
   - Regular security group audits

### Identity and Access Management

1. **IAM Roles for Service Accounts (IRSA)**
   - Use IRSA instead of storing AWS credentials
   - Each pod gets its own IAM role via service account
   - Fine-grained permissions per service

2. **RBAC (Role-Based Access Control)**
   - Implement Kubernetes RBAC for cluster access
   - Separate roles for developers, operators, and admins
   - Regular access reviews

3. **Pod Security Standards**
   - Enforce Pod Security Standards (restricted profile)
   - Prevent privilege escalation
   - Run containers as non-root users

### Secrets Management

1. **AWS Secrets Manager**
   - Store database credentials, API keys, and certificates
   - Automatic rotation for database passwords (every 30 days)
   - Use External Secrets Operator to sync secrets to Kubernetes

2. **Encryption**
   - **At Rest**: EBS volumes encrypted with KMS, RDS encrypted, S3 server-side encryption
   - **In Transit**: TLS 1.2+ for all connections, database SSL connections required
   - **KMS**: Use customer-managed keys (CMK) for encryption

### Container Security

1. **Image Scanning**
   - Scan container images with Trivy or AWS ECR scanning
   - Block deployment of images with critical vulnerabilities
   - Regular base image updates

2. **Image Signing**
   - Sign container images with Cosign or Notary
   - Verify image signatures before deployment
   - Prevent deployment of tampered images

3. **Runtime Security**
   - Use Falco or AWS GuardDuty for runtime threat detection
   - Monitor for suspicious container behavior
   - Alert on security events

### Compliance and Monitoring

1. **Logging**
   - Centralized logging with CloudWatch Logs
   - Application logs, access logs, and audit logs
   - Log retention: 30 days (dev), 90 days (prod)

2. **Monitoring and Alerting**
   - CloudWatch metrics for CPU, memory, disk, network
   - Custom application metrics (request rate, error rate, latency)
   - Alarms for high error rates, high latency, low availability

3. **Backup and Disaster Recovery**
   - RDS automated backups: 7-day retention
   - Cross-region snapshot replication for disaster recovery
   - Test restore procedures quarterly

## Instance Sizing Recommendations

### Development Environment

| Component | Instance Type | vCPU | RAM | Storage | Rationale |
|-----------|--------------|------|-----|---------|-----------|
| EKS Nodes | t3.medium | 2 | 4 GiB | 20 GB | Cost-effective for dev workloads |
| RDS PostgreSQL | db.t3.medium | 2 | 4 GiB | 100 GB GP3 | Sufficient for dev database |
| ElastiCache Redis | cache.t3.micro | 1 | 0.5 GiB | N/A | Minimal caching needs |
| ALB | Application Load Balancer | N/A | N/A | N/A | Pay-per-use, no instance needed |

**Estimated Monthly Cost**: ~$150-200

### Production Environment (Small Scale)

| Component | Instance Type | vCPU | RAM | Storage | Rationale |
|-----------|--------------|------|-----|---------|-----------|
| EKS Nodes | t3.large (x3) | 2 | 8 GiB | 50 GB | 3 nodes for HA, moderate traffic |
| RDS PostgreSQL | db.r5.large | 2 | 16 GiB | 200 GB GP3 | Multi-AZ, sufficient for moderate load |
| RDS Read Replica | db.r5.large | 2 | 16 GiB | N/A | Read scaling |
| ElastiCache Redis | cache.r6g.large | 2 | 13.07 GiB | N/A | Multi-AZ, sufficient caching |
| ALB | Application Load Balancer | N/A | N/A | N/A | Pay-per-use |

**Estimated Monthly Cost**: ~$800-1000

### Production Environment (Medium Scale)

| Component | Instance Type | vCPU | RAM | Storage | Rationale |
|-----------|--------------|------|-----|---------|-----------|
| EKS Nodes | m5.large (x6) | 2 | 8 GiB | 100 GB | 6 nodes across 3 AZs, higher traffic |
| RDS PostgreSQL | db.r5.xlarge | 4 | 32 GiB | 500 GB GP3 | Multi-AZ, higher performance |
| RDS Read Replicas | db.r5.large (x2) | 2 | 16 GiB | N/A | 2 read replicas for scaling |
| ElastiCache Redis | cache.r6g.xlarge | 4 | 26.32 GiB | N/A | Cluster mode, high throughput |
| ALB | Application Load Balancer | N/A | N/A | N/A | Pay-per-use |

**Estimated Monthly Cost**: ~$2000-2500

### Production Environment (Large Scale)

| Component | Instance Type | vCPU | RAM | Storage | Rationale |
|-----------|--------------|------|-----|---------|-----------|
| EKS Nodes | m5.xlarge (x9) | 4 | 16 GiB | 200 GB | 9 nodes, high traffic capacity |
| RDS PostgreSQL | db.r5.2xlarge | 8 | 64 GiB | 1 TB GP3 | Multi-AZ, high-performance |
| RDS Read Replicas | db.r5.xlarge (x3) | 4 | 32 GiB | N/A | 3 read replicas, geographic distribution |
| ElastiCache Redis | cache.r6g.2xlarge | 8 | 52.82 GiB | N/A | Cluster mode, very high throughput |
| ALB | Application Load Balancer | N/A | N/A | N/A | Pay-per-use |

**Estimated Monthly Cost**: ~$5000-6000

### Scaling Guidelines

- **Start Small**: Begin with small/medium production sizing and scale up based on metrics
- **Monitor First**: Use CloudWatch and RDS Performance Insights to identify bottlenecks
- **Scale Horizontally First**: Add more pods/nodes before scaling up instance sizes
- **Right-Size**: Regularly review and adjust instance sizes based on actual usage
- **Reserved Instances**: Consider Reserved Instances for predictable workloads (30-50% savings)

## Cost Optimization

1. **Use Spot Instances**: For non-critical workloads (dev/test environments)
2. **Reserved Instances**: For predictable production workloads
3. **Auto-Scaling**: Scale down during off-peak hours
4. **S3 Lifecycle Policies**: Move old logs to Glacier for cost savings
5. **CloudWatch Logs Retention**: Set appropriate retention periods
6. **Right-Sizing**: Regularly review and adjust instance sizes

## High Availability

- **Multi-AZ Deployment**: All critical services deployed across 3 availability zones
- **Database Multi-AZ**: RDS primary and standby in different AZs
- **Load Balancer**: ALB automatically distributes traffic across healthy targets
- **Health Checks**: Comprehensive health checks at multiple levels (ALB, Kubernetes, application)
- **Automatic Failover**: RDS automatic failover, ALB automatic target replacement

## Disaster Recovery

- **RDS Snapshots**: Automated daily snapshots, 7-day retention
- **Cross-Region Replication**: Replicate snapshots to secondary region
- **Backup Testing**: Quarterly restore testing
- **RTO (Recovery Time Objective)**: 1-2 hours
- **RPO (Recovery Point Objective)**: 15 minutes (RDS point-in-time recovery)
