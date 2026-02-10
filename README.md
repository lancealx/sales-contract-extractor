# Sales Contract Extractor

AI-powered document extraction system for real estate sales contracts using Tesseract OCR and LangExtract.

## Architecture

- **Backend**: FastAPI (Python)
  - Tesseract OCR for document processing
  - LangExtract for structured data extraction
  - Firestore for data persistence
  - Deployed on GCP Cloud Run

- **Frontend**: React + TypeScript
  - Tailwind CSS for styling
  - PDF/image upload and preview
  - Field-by-field verification with click-to-source

## Features

- Upload PDF or image files of sales contracts
- Automatic OCR text extraction
- AI-powered extraction of 20+ fields:
  - Buyer/seller information
  - Property details
  - Purchase price & terms
  - Key dates & deadlines
  - Contingencies
  - Financing details
- Human review interface with confidence scores
- Click-to-source verification
- GCP Cloud Run deployment

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Tesseract OCR installed
- GCP project (for deployment)

### Local Development

```bash
# Install backend dependencies
cd backend
pip install -r requirements.txt

# Install frontend dependencies
cd ../frontend
npm install

# Start both (from root)
npm run dev
```

### Build

```bash
npm run build
```

### Test

```bash
npm test
```

## Deployment

```bash
gcloud builds submit --config cloudbuild.yaml
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `GCP_PROJECT_ID` | GCP project ID |
| `GCP_STORAGE_BUCKET` | GCS bucket for document storage |
| `FIRESTORE_COLLECTION` | Firestore collection name |
| `LANGEXTRACT_API_KEY` | LangExtract API key |
| `TESSERACT_CMD` | Path to Tesseract binary |
