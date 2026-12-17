
#!/bin/bash

# Stop execution if any command fails
set -e

echo "================================"
echo "   ShopSphere Deployment"
echo "================================"

# Step 1: TypeScript validation
echo "[1/5] Checking TypeScript..."
npm run typecheck

# Step 2: Code quality check
echo "[2/5] Running ESLint..."
npm run lint

# Step 3: Production build
echo "[3/5] Building production files..."
npm run build

# Step 4: Deploy to Nginx
echo "[4/5] Deploying to Nginx..."
sudo cp -a dist/. /var/www/shopsphere/

# Step 5: Verify deployment
echo "[5/5] Verifying Nginx..."

if curl -fsS http://localhost/ -o /dev/null; then
    echo "Website is responding successfully!"
else
    echo "Deployment verification failed!"
    exit 1
fi

echo "================================"
echo "   Deployment Successful!"
echo "================================"
