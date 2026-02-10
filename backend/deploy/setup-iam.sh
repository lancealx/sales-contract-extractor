#!/bin/bash
# Setup IAM roles and service account for Cloud Run deployment
# Usage: ./setup-iam.sh [project_id]

set -euo pipefail

PROJECT_ID="${1:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${REGION:-us-central1}"
SERVICE_ACCOUNT_NAME="cloud-run-sa"
SERVICE_ACCOUNT_EMAIL="${SERVICE_ACCOUNT_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

if [[ -z "${PROJECT_ID}" ]]; then
    echo "Error: No project ID provided and no default project configured"
    echo "Usage: ./setup-iam.sh PROJECT_ID"
    exit 1
fi

echo "=========================================="
echo "Setting up IAM for Cloud Run"
echo "=========================================="
echo "Project ID:     ${PROJECT_ID}"
echo "Service Account: ${SERVICE_ACCOUNT_EMAIL}"
echo "=========================================="

# Enable required APIs
echo ""
echo "Enabling required APIs..."
gcloud services enable iam.googleapis.com --project="${PROJECT_ID}"
gcloud services enable run.googleapis.com --project="${PROJECT_ID}"
gcloud services enable artifactregistry.googleapis.com --project="${PROJECT_ID}"
gcloud services enable secretmanager.googleapis.com --project="${PROJECT_ID}"
gcloud services enable firestore.googleapis.com --project="${PROJECT_ID}"
gcloud services enable cloudbuild.googleapis.com --project="${PROJECT_ID}"

# Create service account if it doesn't exist
echo ""
echo "Creating service account..."
if gcloud iam service-accounts list --filter="email:${SERVICE_ACCOUNT_EMAIL}" --format="value(email)" | grep -q "${SERVICE_ACCOUNT_EMAIL}"; then
    echo "Service account ${SERVICE_ACCOUNT_EMAIL} already exists"
else
    gcloud iam service-accounts create "${SERVICE_ACCOUNT_NAME}" \
        --display-name="Cloud Run Service Account" \
        --description="Service account for Cloud Run deployments" \
        --project="${PROJECT_ID}"
    echo "Service account created"
fi

# Grant necessary roles to the service account
echo ""
echo "Granting IAM roles to service account..."

# Cloud Run Invoker - allows the service to be invoked
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/run.invoker" \
    --condition=None

# Firestore User - allows read/write access to Firestore
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/datastore.user" \
    --condition=None

# Secret Manager Secret Accessor - allows reading secrets
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/secretmanager.secretAccessor" \
    --condition=None

# Cloud Trace Agent - for distributed tracing
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/cloudtrace.agent" \
    --condition=None

# Cloud Logging - for writing logs
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/logging.logWriter" \
    --condition=None

# Cloud Monitoring - for metrics
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/monitoring.metricWriter" \
    --condition=None

# Artifact Registry Reader - for pulling images
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/artifactregistry.reader" \
    --condition=None

echo ""
echo "Granting Cloud Build service account permissions..."

# Get Cloud Build service account
CLOUDBUILD_SA="${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com"

# Grant Cloud Build service account permissions to deploy to Cloud Run
gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${CLOUDBUILD_SA}" \
    --role="roles/run.admin" \
    --condition=None

# Grant Cloud Build service account permissions to act as the Cloud Run service account
gcloud iam service-accounts add-iam-policy-binding "${SERVICE_ACCOUNT_EMAIL}" \
    --member="serviceAccount:${CLOUDBUILD_SA}" \
    --role="roles/iam.serviceAccountUser" \
    --project="${PROJECT_ID}"

echo ""
echo "=========================================="
echo "IAM setup complete!"
echo "=========================================="
echo ""
echo "Service Account: ${SERVICE_ACCOUNT_EMAIL}"
echo ""
echo "Granted roles:"
echo "  - roles/run.invoker"
echo "  - roles/datastore.user"
echo "  - roles/secretmanager.secretAccessor"
echo "  - roles/cloudtrace.agent"
echo "  - roles/logging.logWriter"
echo "  - roles/monitoring.metricWriter"
echo "  - roles/artifactregistry.reader"
echo ""
echo "=========================================="
