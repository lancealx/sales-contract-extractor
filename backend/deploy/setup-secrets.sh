#!/bin/bash
# Setup secrets in Google Secret Manager
# Usage: ./setup-secrets.sh [project_id]

set -euo pipefail

PROJECT_ID="${1:-$(gcloud config get-value project 2>/dev/null)}"

if [[ -z "${PROJECT_ID}" ]]; then
    echo "Error: No project ID provided and no default project configured"
    echo "Usage: ./setup-secrets.sh PROJECT_ID"
    exit 1
fi

echo "=========================================="
echo "Setting up Google Secret Manager"
echo "=========================================="
echo "Project ID: ${PROJECT_ID}"
echo "=========================================="

# Enable Secret Manager API
gcloud services enable secretmanager.googleapis.com --project="${PROJECT_ID}"

# Function to create or update a secret
create_secret() {
    local secret_name="$1"
    local secret_value="$2"
    
    if gcloud secrets list --filter="name:${secret_name}" --format="value(name)" | grep -q "${secret_name}"; then
        echo "Secret ${secret_name} already exists. Adding new version..."
        echo -n "${secret_value}" | gcloud secrets versions add "${secret_name}" --data-file=-
    else
        echo "Creating secret ${secret_name}..."
        echo -n "${secret_value}" | gcloud secrets create "${secret_name}" --data-file=-
    fi
}

# Setup OpenAI API Key
echo ""
echo "Setting up OpenAI API Key..."
read -rp "Enter your OpenAI API Key (or press Enter to skip): " openai_key
if [[ -n "${openai_key}" ]]; then
    create_secret "openai-api-key" "${openai_key}"
fi

# Setup Service Account Key (optional, for local development)
echo ""
echo "Setting up Service Account Key for local development..."
SERVICE_ACCOUNT="cloud-run-sa@${PROJECT_ID}.iam.gserviceaccount.com"
read -rp "Create service account key for local development? (y/n): " create_key
if [[ "${create_key}" == "y" ]]; then
    # Check if service account exists
    if gcloud iam service-accounts list --filter="email:${SERVICE_ACCOUNT}" --format="value(email)" | grep -q "${SERVICE_ACCOUNT}"; then
        KEY_FILE="/tmp/sa-key-${PROJECT_ID}.json"
        gcloud iam service-accounts keys create "${KEY_FILE}" \
            --iam-account="${SERVICE_ACCOUNT}" \
            --project="${PROJECT_ID}"
        
        # Read and store the key
        KEY_CONTENT=$(cat "${KEY_FILE}")
        create_secret "sa-key" "${KEY_CONTENT}"
        
        # Clean up local file
        rm -f "${KEY_FILE}"
        echo "Service account key stored in Secret Manager"
    else
        echo "Warning: Service account ${SERVICE_ACCOUNT} does not exist"
        echo "Run ./setup-iam.sh first"
    fi
fi

echo ""
echo "=========================================="
echo "Secret setup complete!"
echo "=========================================="
echo ""
echo "Created secrets:"
gcloud secrets list --format="table(name,createTime)"
echo ""
echo "=========================================="
