#!/bin/bash
# Deploy script for local deployment to Cloud Run
# Usage: ./deploy.sh [environment]
# Environment: development (default), staging, production

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENVIRONMENT="${1:-development}"

# Load environment-specific configuration
if [[ -f "${SCRIPT_DIR}/config/${ENVIRONMENT}.env" ]]; then
    echo "Loading configuration for ${ENVIRONMENT}..."
    set -a
    source "${SCRIPT_DIR}/config/${ENVIRONMENT}.env"
    set +a
else
    echo "Warning: No configuration file found for ${ENVIRONMENT}"
fi

# Default values (override in config files)
PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}"
REGION="${REGION:-us-central1}"
SERVICE_NAME="${SERVICE_NAME:-sales-contract-extractor}"
REPO_NAME="${REPO_NAME:-cloud-run-images}"
SERVICE_ACCOUNT="${SERVICE_ACCOUNT:-cloud-run-sa@${PROJECT_ID}.iam.gserviceaccount.com}"
MEMORY="${MEMORY:-4Gi}"
CPU="${CPU:-2}"
CONCURRENCY="${CONCURRENCY:-80}"
MAX_INSTANCES="${MAX_INSTANCES:-10}"
MIN_INSTANCES="${MIN_INSTANCES:-0}"
TIMEOUT="${TIMEOUT:-300s}"

echo "=========================================="
echo "Deploying to Cloud Run"
echo "=========================================="
echo "Environment:    ${ENVIRONMENT}"
echo "Project ID:     ${PROJECT_ID}"
echo "Region:         ${REGION}"
echo "Service Name:   ${SERVICE_NAME}"
echo "Service Account: ${SERVICE_ACCOUNT}"
echo "=========================================="

# Verify gcloud is installed and configured
if ! command -v gcloud &> /dev/null; then
    echo "Error: gcloud CLI is not installed"
    exit 1
fi

# Verify project is set
if [[ -z "${PROJECT_ID}" ]]; then
    echo "Error: GCP_PROJECT_ID is not set and no default project configured"
    echo "Run: gcloud config set project YOUR_PROJECT_ID"
    exit 1
fi

# Verify service account exists
echo "Verifying service account..."
if ! gcloud iam service-accounts list --filter="email:${SERVICE_ACCOUNT}" --format="value(email)" | grep -q "${SERVICE_ACCOUNT}"; then
    echo "Error: Service account ${SERVICE_ACCOUNT} does not exist"
    echo "Create it with: ./deploy/setup-iam.sh"
    exit 1
fi

# Enable required APIs
echo "Enabling required APIs..."
gcloud services enable run.googleapis.com --project="${PROJECT_ID}"
gcloud services enable artifactregistry.googleapis.com --project="${PROJECT_ID}"
gcloud services enable secretmanager.googleapis.com --project="${PROJECT_ID}"
gcloud services enable firestore.googleapis.com --project="${PROJECT_ID}"

# Create Artifact Registry repository if it doesn't exist
echo "Checking Artifact Registry repository..."
if ! gcloud artifacts repositories list --location="${REGION}" --filter="name:${REPO_NAME}" --format="value(name)" | grep -q "${REPO_NAME}"; then
    echo "Creating Artifact Registry repository..."
    gcloud artifacts repositories create "${REPO_NAME}" \
        --repository-format=docker \
        --location="${REGION}" \
        --description="Docker images for Cloud Run services"
fi

# Configure Docker auth
echo "Configuring Docker authentication..."
gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet

# Build the container image
echo "Building container image..."
IMAGE_TAG="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/${SERVICE_NAME}:$(date +%Y%m%d-%H%M%S)"
IMAGE_LATEST="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/${SERVICE_NAME}:latest"

docker build \
    -t "${IMAGE_TAG}" \
    -t "${IMAGE_LATEST}" \
    -f "${PROJECT_ROOT}/Dockerfile" \
    "${PROJECT_ROOT}"

# Push the image
echo "Pushing container image..."
docker push "${IMAGE_TAG}"
docker push "${IMAGE_LATEST}"

# Deploy to Cloud Run
echo "Deploying to Cloud Run..."
gcloud run deploy "${SERVICE_NAME}" \
    --image="${IMAGE_TAG}" \
    --region="${REGION}" \
    --platform=managed \
    --service-account="${SERVICE_ACCOUNT}" \
    --allow-unauthenticated \
    --port=8000 \
    --memory="${MEMORY}" \
    --cpu="${CPU}" \
    --concurrency="${CONCURRENCY}" \
    --max-instances="${MAX_INSTANCES}" \
    --min-instances="${MIN_INSTANCES}" \
    --timeout="${TIMEOUT}" \
    --set-env-vars="GCP_PROJECT_ID=${PROJECT_ID},FIREBASE_PROJECT_ID=${PROJECT_ID},APP_ENV=${ENVIRONMENT}" \
    --set-secrets="OPENAI_API_KEY=openai-api-key:latest" \
    --project="${PROJECT_ID}"

# Get the service URL
echo "Getting service URL..."
SERVICE_URL=$(gcloud run services describe "${SERVICE_NAME}" \
    --region="${REGION}" \
    --platform=managed \
    --format="value(status.url)" \
    --project="${PROJECT_ID}")

echo ""
echo "=========================================="
echo "Deployment complete!"
echo "=========================================="
echo "Service URL: ${SERVICE_URL}"
echo "Image: ${IMAGE_TAG}"
echo "=========================================="

# Run smoke tests
echo ""
echo "Running smoke tests..."
sleep 5  # Wait for service to be ready

if curl -sf "${SERVICE_URL}/health" > /dev/null; then
    echo "Health check passed!"
else
    echo "Warning: Health check failed"
    exit 1
fi

echo ""
echo "Deployment successful!"
