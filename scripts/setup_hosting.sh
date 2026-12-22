#!/usr/bin/env bash
# Sekali jalan di Google Cloud Shell: bikin situs Firebase Hosting dan izin deploy buat GitHub Actions.
# Yang boleh cuma workflow di branch main repo ini, dan izinnya cuma Hosting. Ga ada kunci yang dibikin.
set -euo pipefail
PROJECT=ai-game-arena-capstone SITE=sigmagenk REPO=harits766/ai-game-generator
SA=deploy-web@$PROJECT.iam.gserviceaccount.com
NUM=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
POOL=projects/$NUM/locations/global/workloadIdentityPools/github

gcloud services enable firebasehosting.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com \
  cloudresourcemanager.googleapis.com --project $PROJECT

curl -sf -X POST "https://firebasehosting.googleapis.com/v1beta1/projects/$PROJECT/sites?siteId=$SITE" \
  -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "x-goog-user-project: $PROJECT" \
  -H 'Content-Type: application/json' -d '{}' || echo "situs $SITE ga kebikin (udah ada, atau namanya dipakai orang)"

gcloud iam service-accounts describe $SA --project $PROJECT >/dev/null 2>&1 ||
  gcloud iam service-accounts create deploy-web --display-name="GitHub deploy web" --project $PROJECT
gcloud iam workload-identity-pools describe github --location=global --project $PROJECT >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools create github --location=global --project $PROJECT
CMD=create-oidc
gcloud iam workload-identity-pools providers describe repo --workload-identity-pool=github --location=global --project $PROJECT >/dev/null 2>&1 &&
  CMD=update-oidc
gcloud iam workload-identity-pools providers $CMD repo --workload-identity-pool=github --location=global \
  --project $PROJECT --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping='google.subject=assertion.sub,attribute.repository=assertion.repository' \
  --attribute-condition="assertion.repository=='$REPO' && assertion.ref=='refs/heads/main'"
sleep 10   # service account baru butuh beberapa detik sebelum bisa dikasih izin
gcloud iam service-accounts add-iam-policy-binding $SA --project $PROJECT --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/$POOL/attribute.repository/$REPO" --format=none
gcloud projects add-iam-policy-binding $PROJECT --member="serviceAccount:$SA" --role=roles/firebasehosting.admin \
  --condition=None --format=none
echo "SELESAI provider=$POOL/providers/repo akun=$SA"
