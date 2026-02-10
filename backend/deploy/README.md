# Cloud Run Deployment

This directory contains scripts and configuration for deploying the Sales Contract Extractor backend to Google Cloud Run.

## Prerequisites

1. [Google Cloud SDK](https://cloud.google.com/sdk/docs/install) installed and configured
2. [Docker](https://docs.docker.com/get-docker/) installed
3. Access to a Google Cloud project with billing enabled
4. Appropriate IAM permissions to create resources

## Quick Start

### 1. Setup IAM and Service Account

```bash
cd backend/deploy
./setup-iam.sh YOUR_PROJECT_ID
```

This creates:
- A service account for Cloud Run (`cloud-run-sa@PROJECT_ID.iam.gserviceaccount.com`)
- Required IAM roles for Firestore, Secret Manager, Cloud Run, etc.

### 2. Setup Secrets

```bash
./setup-secrets.sh YOUR_PROJECT_ID
```

This stores sensitive configuration in Google Secret Manager:
- `openai-api-key`: Your OpenAI API key for LangExtract
- `sa-key`: Service account key (optional, for local development)

### 3. Deploy to Cloud Run

```bash
# Deploy to development
./deploy.sh development

# Deploy to production
./deploy.sh production
```

## Configuration

Environment-specific configuration is stored in `config/`:

- `development.env`: Development environment settings
- `production.env`: Production environment settings

Copy these files and customize for your project:

```bash
cp config/development.env config/development.local.env
# Edit config/development.local.env with your values
```

## Configuration Options

| Variable | Description | Default |
|----------|-------------|---------|
| `PROJECT_ID` | GCP Project ID | Current gcloud project |
| `REGION` | GCP Region | us-central1 |
| `SERVICE_NAME` | Cloud Run service name | sales-contract-extractor |
| `MEMORY` | Memory allocation | 4Gi |
| `CPU` | CPU allocation | 2 |
| `MAX_INSTANCES` | Maximum instances | 10 |
| `MIN_INSTANCES` | Minimum instances (keeps warm) | 0 |

## CI/CD with GitHub Actions

The repository includes a GitHub Actions workflow (`.github/workflows/deploy.yml`) that:

1. Runs tests on every PR
2. Builds and deploys to Cloud Run on push to `main`

### Required GitHub Secrets

Add these secrets to your GitHub repository:

- `GCP_PROJECT_ID`: Your GCP project ID
- `WORKLOAD_IDENTITY_PROVIDER`: Workload Identity Federation provider (recommended) or
- `GCP_SA_KEY`: Service account key JSON (legacy)

### Setting up Workload Identity Federation (Recommended)

1. Create a Workload Identity Pool:

```bash
gcloud iam workload-identity-pools create "github-pool" \
    --project="YOUR_PROJECT_ID" \
    --location="global" \
    --display-name="GitHub Actions Pool"
```

2. Create a Workload Identity Provider:

```bash
gcloud iam workload-identity-pools providers create-oidc "github-provider" \
    --project="YOUR_PROJECT_ID" \
    --location="global" \
    --workload-identity-pool="github-pool" \
    --display-name="GitHub Provider" \
    --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository" \
    --issuer-uri="https://token.actions.githubusercontent.com"
```

3. Allow the GitHub Actions service account to impersonate:

```bash
gcloud iam service-accounts add-iam-policy-binding \
    "github-actions@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/iam.workloadIdentityUser" \
    --member="principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github-pool/attribute.repository/YOUR_GITHUB_USERNAME/YOUR_REPO_NAME"
```

## Manual Deployment with gcloud

If you prefer to deploy manually without the script:

```bash
# Build and push
gcloud builds submit --config cloudbuild.yaml

# Or deploy directly
gcloud run deploy sales-contract-extractor \
    --source backend \
    --region us-central1 \
    --allow-unauthenticated
```

## Troubleshooting

### Permission Denied

If you see permission errors, ensure your user has these roles:
- `roles/run.admin` - Manage Cloud Run services
- `roles/iam.serviceAccountUser` - Act as service accounts
- `roles/artifactregistry.admin` - Manage container registry

### Service Account Issues

If the service account doesn't exist:
```bash
./setup-iam.sh YOUR_PROJECT_ID
```

### Secret Not Found

Ensure secrets are created:
```bash
./setup-secrets.sh YOUR_PROJECT_ID
```

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  GitHub Actions │────▶│  Cloud Build    │────▶│  Artifact       │
│  (CI/CD)        │     │  (Build Image)  │     │  Registry       │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                          │
                                                          ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Firestore      │◀────│  Cloud Run      │◀────│  Secret         │
│  (Database)     │     │  (API Service)  │     │  Manager        │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```
