# ShopSphere – Stage 1 Screenshots

These screenshots document the ShopSphere application and its local self-hosted deployment on Ubuntu.

## Application Screenshots

1. `01-shopsphere-homepage.webp` – Homepage served through Nginx at `http://127.0.0.1`.
2. `02-product-catalogue.webp` – Product listing and catalogue interface.
3. `03-shopping-bag.webp` – Shopping bag and checkout entry point.
4. `04-order-confirmation-demo-mode.webp` – Order confirmation. Payment is in demo mode; no payment was collected.

## Infrastructure and Deployment Evidence

5. `05-nginx-configuration-and-api-verification.webp` – Nginx reverse-proxy configuration, successful configuration test, and API HTTP 200 response.
6. `06-fastapi-application-logs.webp` – FastAPI/Uvicorn startup and request logs, including troubleshooting evidence.
7. `07-nginx-postgresql-and-uvicorn-status.webp` – Nginx and PostgreSQL service status, plus Uvicorn listening on `127.0.0.1:8000`.

## Deployment Scope

These screenshots demonstrate Stage 1: local self-hosted deployment using Ubuntu, Nginx, FastAPI and PostgreSQL.

They do not represent an AWS deployment.
