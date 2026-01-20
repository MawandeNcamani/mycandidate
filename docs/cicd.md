# CI/CD Pipeline for MyCandidate on AWS EKS

## Overview

This document describes the Continuous Integration and Continuous Deployment (CI/CD) pipeline for the MyCandidate application, deploying to Amazon EKS using GitHub Actions, Amazon ECR, and Kubernetes.

## Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    GitHub Repository                            │
│  - Source Code                                                  │
│  - GitHub Actions Workflows                                     │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              GitHub Actions (CI/CD Pipeline)                     │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  1. Code Checkout                                       │   │
│  │  2. Lint & Format Check                                 │   │
│  │  3. Unit Tests (pytest)                                 │   │
│  │  4. Build Docker Image                                  │   │
│  │  5. Security Scanning (Trivy)                          │   │
│  │  6. Push to ECR                                         │   │
│  │  7. Deploy to EKS (Helm/Kustomize)                      │   │
│  │  8. Smoke Tests                                         │   │
│  └──────────────────────────────────────────────────────────┘   │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              Amazon ECR (Container Registry)                    │
│  - Image Storage                                                │
│  - Image Scanning                                                │
│  - Image Tagging (git commit SHA, branch name)                  │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│              Amazon EKS (Kubernetes Cluster)                    │
│  - Deployment via Helm Charts                                   │
│  - Rolling Updates                                              │
│  - Health Checks                                                │
└─────────────────────────────────────────────────────────────────┘
```

## Pipeline Stages

### Stage 1: Code Quality and Testing

**Trigger**: Push to `dev` or `main` branches, Pull Requests

**Steps**:
1. **Checkout Code**
   ```yaml
   - uses: actions/checkout@v4
   ```

2. **Set Up Python**
   ```yaml
   - uses: actions/setup-python@v4
     with:
       python-version: '3.10'
   ```

3. **Install Dependencies**
   ```yaml
   - name: Install dependencies
     run: |
       python -m pip install --upgrade pip
       pip install -r requirements.txt
       pip install pytest pytest-cov flake8 black
   ```

4. **Lint Code**
   ```yaml
   - name: Lint with flake8
     run: |
       flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
       flake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics
   ```

5. **Run Unit Tests**
   ```yaml
   - name: Run tests
     run: |
       pytest tests/ -v --cov=main --cov-report=xml
     env:
       DATABASE_URL: postgresql://test:test@localhost:5432/test_db
       REDIS_URL: redis://localhost:6379/0
   ```

6. **Code Coverage Check**
   ```yaml
   - name: Check coverage
     run: |
       coverage report --fail-under=70
   ```

### Stage 2: Build and Security Scan

**Trigger**: After successful tests

**Steps**:
1. **Configure AWS Credentials (OIDC)**
   ```yaml
   - name: Configure AWS credentials
     uses: aws-actions/configure-aws-credentials@v4
     with:
       role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
       aws-region: us-east-1
       role-session-name: GitHubActions-CICD
   ```

2. **Login to Amazon ECR**
   ```yaml
   - name: Login to Amazon ECR
     id: login-ecr
     uses: aws-actions/amazon-ecr-login@v2
   ```

3. **Build Docker Image**
   ```yaml
   - name: Build, tag, and push image to Amazon ECR
     env:
       ECR_REGISTRY: ${{ steps.login-ecr.outputs.registry }}
       ECR_REPOSITORY: mycandidate
       IMAGE_TAG: ${{ github.sha }}
     run: |
       docker build -t $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG .
       docker tag $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG $ECR_REGISTRY/$ECR_REPOSITORY:latest
       docker push $ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG
       docker push $ECR_REGISTRY/$ECR_REPOSITORY:latest
   ```

4. **Security Scanning with Trivy**
   ```yaml
   - name: Run Trivy vulnerability scanner
     uses: aquasecurity/trivy-action@master
     with:
       image-ref: ${{ steps.login-ecr.outputs.registry }}/mycandidate:${{ github.sha }}
       format: 'sarif'
       output: 'trivy-results.sarif'
       severity: 'CRITICAL,HIGH'
       exit-code: '1'
   
   - name: Upload Trivy results to GitHub Security
     uses: github/codeql-action/upload-sarif@v2
     if: always()
     with:
       sarif_file: 'trivy-results.sarif'
   ```

### Stage 3: Deploy to EKS

**Trigger**: 
- `dev` branch → Deploy to development environment
- `main` branch → Deploy to production (with manual approval)

**Steps**:
1. **Install kubectl and Helm**
   ```yaml
   - name: Install kubectl
     uses: azure/setup-kubectl@v3
   
   - name: Install Helm
     uses: azure/setup-helm@v3
   ```

2. **Configure kubectl for EKS**
   ```yaml
   - name: Configure kubectl
     run: |
       aws eks update-kubeconfig --name mycandidate-cluster --region us-east-1
   ```

3. **Deploy to Development (Automatic)**
   ```yaml
   - name: Deploy to EKS (Development)
     if: github.ref == 'refs/heads/dev'
     run: |
       helm upgrade --install mycandidate ./helm/mycandidate \
         --namespace dev \
         --create-namespace \
         --set image.tag=${{ github.sha }} \
         --set environment=development \
         --wait
   ```

4. **Deploy to Production (Manual Approval)**
   ```yaml
   - name: Deploy to EKS (Production)
     if: github.ref == 'refs/heads/main'
     uses: trstringer/manual-approval@v1
     with:
       secret: ${{ github.TOKEN }}
       approvers: wasim@opencitieslab.org
       minimum-approvals: 1
       issue-title: "Deploy to Production"
   
   - name: Deploy to Production
     if: github.ref == 'refs/heads/main'
     run: |
       helm upgrade --install mycandidate ./helm/mycandidate \
         --namespace production \
         --create-namespace \
         --set image.tag=${{ github.sha }} \
         --set environment=production \
         --set replicas=3 \
         --wait
   ```

5. **Run Smoke Tests**
   ```yaml
   - name: Smoke tests
     run: |
       kubectl wait --for=condition=ready pod -l app=mycandidate -n ${{ env.NAMESPACE }} --timeout=300s
       # Test health endpoint
       POD_NAME=$(kubectl get pods -l app=mycandidate -n ${{ env.NAMESPACE }} -o jsonpath='{.items[0].metadata.name}')
       kubectl exec $POD_NAME -n ${{ env.NAMESPACE }} -- curl -f http://localhost:5000/healthz || exit 1
   ```

## Complete GitHub Actions Workflow

Create `.github/workflows/deploy.yml`:

```yaml
name: Build and Deploy to EKS

on:
  push:
    branches:
      - dev
      - main
  pull_request:
    branches:
      - dev
      - main

env:
  AWS_REGION: us-east-1
  ECR_REPOSITORY: mycandidate
  EKS_CLUSTER: mycandidate-cluster

permissions:
  id-token: write
  contents: read
  pull-requests: write

jobs:
  test:
    name: Test and Lint
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install pytest pytest-cov flake8
      
      - name: Lint with flake8
        run: |
          flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
          flake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics
      
      - name: Run tests
        run: |
          pytest tests/ -v --cov=main --cov-report=xml
        env:
          DATABASE_URL: postgresql://test:test@localhost:5432/test_db
          REDIS_URL: redis://localhost:6379/0
          FLASK_ENV: testing

  build-and-scan:
    name: Build Docker Image and Scan
    runs-on: ubuntu-latest
    needs: test
    if: github.event_name == 'push'
    steps:
      - uses: actions/checkout@v4
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: ${{ env.AWS_REGION }}
          role-session-name: GitHubActions-CICD
      
      - name: Login to Amazon ECR
        id: login-ecr
        uses: aws-actions/amazon-ecr-login@v2
      
      - name: Build Docker image
        run: |
          docker build -t ${{ env.ECR_REPOSITORY }}:${{ github.sha }} .
          docker tag ${{ env.ECR_REPOSITORY }}:${{ github.sha }} ${{ env.ECR_REPOSITORY }}:latest
      
      - name: Run Trivy vulnerability scanner
        uses: aquasecurity/trivy-action@master
        with:
          image-ref: ${{ env.ECR_REPOSITORY }}:${{ github.sha }}
          format: 'sarif'
          output: 'trivy-results.sarif'
          severity: 'CRITICAL,HIGH'
          exit-code: '1'
      
      - name: Upload Trivy results
        uses: github/codeql-action/upload-sarif@v2
        if: always()
        with:
          sarif_file: 'trivy-results.sarif'
      
      - name: Push image to Amazon ECR
        run: |
          docker push ${{ env.ECR_REPOSITORY }}:${{ github.sha }}
          docker push ${{ env.ECR_REPOSITORY }}:latest

  deploy-dev:
    name: Deploy to Development
    runs-on: ubuntu-latest
    needs: build-and-scan
    if: github.ref == 'refs/heads/dev' && github.event_name == 'push'
    environment:
      name: development
    steps:
      - uses: actions/checkout@v4
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: ${{ env.AWS_REGION }}
      
      - name: Install kubectl
        uses: azure/setup-kubectl@v3
      
      - name: Install Helm
        uses: azure/setup-helm@v3
      
      - name: Configure kubectl
        run: |
          aws eks update-kubeconfig --name ${{ env.EKS_CLUSTER }} --region ${{ env.AWS_REGION }}
      
      - name: Deploy to EKS
        run: |
          helm upgrade --install mycandidate ./helm/mycandidate \
            --namespace dev \
            --create-namespace \
            --set image.repository=${{ env.ECR_REPOSITORY }} \
            --set image.tag=${{ github.sha }} \
            --set environment=development \
            --wait --timeout 5m
      
      - name: Verify deployment
        run: |
          kubectl rollout status deployment/mycandidate -n dev --timeout=5m
          kubectl get pods -n dev -l app=mycandidate

  deploy-prod:
    name: Deploy to Production
    runs-on: ubuntu-latest
    needs: build-and-scan
    if: github.ref == 'refs/heads/main' && github.event_name == 'push'
    environment:
      name: production
    steps:
      - uses: actions/checkout@v4
      
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: ${{ env.AWS_REGION }}
      
      - name: Install kubectl
        uses: azure/setup-kubectl@v3
      
      - name: Install Helm
        uses: azure/setup-helm@v3
      
      - name: Configure kubectl
        run: |
          aws eks update-kubeconfig --name ${{ env.EKS_CLUSTER }} --region ${{ env.AWS_REGION }}
      
      - name: Deploy to EKS
        run: |
          helm upgrade --install mycandidate ./helm/mycandidate \
            --namespace production \
            --create-namespace \
            --set image.repository=${{ env.ECR_REPOSITORY }} \
            --set image.tag=${{ github.sha }} \
            --set environment=production \
            --set replicas=3 \
            --wait --timeout 5m
      
      - name: Verify deployment
        run: |
          kubectl rollout status deployment/mycandidate -n production --timeout=5m
          kubectl get pods -n production -l app=mycandidate
      
      - name: Run smoke tests
        run: |
          POD_NAME=$(kubectl get pods -l app=mycandidate -n production -o jsonpath='{.items[0].metadata.name}')
          kubectl exec $POD_NAME -n production -- curl -f http://localhost:5000/healthz || exit 1
```

## AWS IAM Setup for OIDC

### 1. Create OIDC Identity Provider

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1
```

### 2. Create IAM Role for GitHub Actions

Create `github-actions-role-trust-policy.json`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:YOUR_ORG/mycandidate:*"
        }
      }
    }
  ]
}
```

Create the role:

```bash
aws iam create-role \
  --role-name GitHubActions-CICD-Role \
  --assume-role-policy-document file://github-actions-role-trust-policy.json
```

### 3. Attach Policies

```bash
# ECR access
aws iam attach-role-policy \
  --role-name GitHubActions-CICD-Role \
  --policy-arn arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryPowerUser

# EKS access
aws iam attach-role-policy \
  --role-name GitHubActions-CICD-Role \
  --policy-arn arn:aws:iam::aws:policy/AmazonEKSClusterPolicy

# Additional permissions for kubectl
aws iam attach-role-policy \
  --role-name GitHubActions-CICD-Role \
  --policy-arn arn:aws:iam::aws:policy/AmazonEKSWorkerNodePolicy
```

### 4. Add Secret to GitHub

Add the role ARN as a GitHub secret:
- Repository → Settings → Secrets → Actions
- Add secret: `AWS_ROLE_ARN` = `arn:aws:iam::ACCOUNT_ID:role/GitHubActions-CICD-Role`

## Helm Chart Structure

Create a basic Helm chart structure:

```
helm/mycandidate/
├── Chart.yaml
├── values.yaml
├── values-dev.yaml
├── values-prod.yaml
└── templates/
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── configmap.yaml
    └── secrets.yaml
```

## Security Considerations

1. **OIDC Federation**: No long-lived AWS credentials stored in GitHub
2. **Image Scanning**: Trivy scans every image before deployment
3. **Secrets Management**: Use External Secrets Operator to sync from AWS Secrets Manager
4. **Network Policies**: Restrict pod-to-pod communication
5. **RBAC**: Limit Kubernetes permissions for CI/CD service account
6. **Image Signing**: Consider signing images with Cosign for additional security

## Rollback Strategy

```bash
# Rollback to previous version
helm rollback mycandidate -n production

# Rollback to specific revision
helm rollback mycandidate 2 -n production

# View deployment history
helm history mycandidate -n production
```

## Monitoring and Alerting

- **GitHub Actions**: Monitor workflow failures via GitHub notifications
- **CloudWatch**: Monitor EKS cluster and application metrics
- **PagerDuty/Opsgenie**: Alert on deployment failures or health check failures
- **Slack**: Notify team on successful deployments

## Best Practices

1. **Branch Protection**: Require PR reviews and passing CI before merging
2. **Environment Protection**: Require manual approval for production deployments
3. **Blue-Green Deployments**: Consider blue-green strategy for zero-downtime deployments
4. **Canary Deployments**: Gradually roll out new versions to a subset of users
5. **Database Migrations**: Run migrations separately before application deployment
6. **Feature Flags**: Use feature flags to control feature rollouts
