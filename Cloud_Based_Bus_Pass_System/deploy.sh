#!/bin/sh
# Needs the gcloud CLI and two secrets in Secret Manager: bus-secret and bus-db
set -eu
gcloud run deploy cloud-bus-pass --source . --region asia-south1 --allow-unauthenticated \
  --set-secrets SECRET_KEY=bus-secret:latest,DATABASE_URL=bus-db:latest \
  --min-instances 1 --max-instances 20 --concurrency 16 --cpu 1 --memory 512Mi
