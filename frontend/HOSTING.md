# Firebase Hosting Configuration

This directory contains Firebase Hosting configuration for deploying the frontend.

## Setup

1. Install Firebase CLI:
   ```bash
   npm install -g firebase-tools
   ```

2. Login to Firebase:
   ```bash
   firebase login
   ```

3. Initialize Firebase in this directory:
   ```bash
   firebase init hosting
   ```

4. Set up environment variables in `.env.production`:
   ```bash
   cp .env.production.example .env.production
   # Edit .env.production with your actual values
   ```

## Deployment

### Manual Deployment

```bash
npm run deploy:firebase
```

### CI/CD Deployment

The GitHub Actions workflow automatically deploys to Firebase Hosting on pushes to `main`.

Required secrets:
- `FIREBASE_SERVICE_ACCOUNT`: Firebase service account JSON
- `FIREBASE_PROJECT_ID`: Your Firebase project ID
- `VITE_API_URL`: URL of your deployed backend API

## Configuration

The `firebase.json` file configures:
- Public directory: `dist` (Vite build output)
- SPA routing: All routes serve `index.html`
- Caching headers for static assets

## Custom Domain (Optional)

To use a custom domain:

1. Go to Firebase Console → Hosting → Add custom domain
2. Follow the DNS configuration instructions
3. Update `VITE_API_URL` if needed for CORS

## Alternative: Cloud Storage + CDN

If you prefer Cloud Storage over Firebase Hosting:

1. Create a Cloud Storage bucket
2. Build the frontend: `npm run build`
3. Upload to bucket: `gsutil -m cp -r dist/* gs://your-bucket/`
4. Configure Load Balancer with CDN
5. Point your domain to the load balancer
