# Sales Contract Extractor

A document extraction system for real estate sales contracts using Tesseract OCR and LangExtract. Built with FastAPI backend, React frontend, and designed for GCP Cloud Run deployment.

## Features

- **OCR Pipeline**: Tesseract OCR for text extraction from PDFs and images
- **Field Extraction**: LangExtract integration for extracting 20+ contract fields
- **Human Review**: React frontend with field highlighting and click-to-source verification
- **Cloud Ready**: GCP Cloud Run deployment with Firestore storage

## Project Structure

```
sales-contract-extractor/
├── backend/                 # FastAPI Python backend
│   ├── src/                # Source code
│   ├── tests/              # Test suite
│   ├── pyproject.toml      # Python dependencies & config
│   └── requirements.txt    # Pinned requirements
├── frontend/               # React + TypeScript + Vite frontend
│   ├── src/               # Source code
│   ├── index.html         # Vite entry point
│   ├── package.json       # Node dependencies
│   └── vite.config.ts     # Vite configuration
├── packages/              # Shared packages
│   └── types/            # Shared TypeScript definitions
├── .env.example          # Environment template
├── .gitignore           # Git ignore rules
└── README.md            # This file
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Tesseract OCR (for local development)
- Google Cloud SDK (for deployment)

### Backend Setup

```bash
# Create virtual environment
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Run development server
uvicorn src.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### Frontend Setup

```bash
cd frontend
npm install

# Run development server
npm run dev
```

The frontend will be available at `http://localhost:3000`

### Shared Types

```bash
cd packages/types
npm install
npm run build
```

## Development

### Running Tests

```bash
# Backend tests
cd backend && pytest

# Frontend tests
cd frontend && npm test

# All tests
npm run test
```

### Type Checking

```bash
# Frontend
cd frontend && npm run typecheck

# Shared types
cd packages/types && npm run typecheck
```

### Code Quality

Backend:
```bash
cd backend
black src tests
ruff check src tests
mypy src
```

Frontend:
```bash
cd frontend
npm run lint
npm run lint:fix
```

## Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
# GCP
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account.json

# Firebase
FIREBASE_PROJECT_ID=your-project-id

# OpenAI (for LangExtract)
OPENAI_API_KEY=sk-...

# App
APP_ENV=development
LOG_LEVEL=INFO
```

## Deployment

### GCP Cloud Run

```bash
gcloud builds submit --config cloudbuild.yaml
gcloud run deploy sales-contract-extractor --image gcr.io/PROJECT_ID/sales-contract-extractor
```

## API Endpoints

- `GET /health` - Health check
- `POST /api/extract` - Upload and extract contract
- `GET /api/contracts/{id}` - Retrieve extracted contract
- `POST /api/contracts/{id}/verify` - Submit verification

## License

MIT
