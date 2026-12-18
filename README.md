# ShopSphere – Full-Stack E-Commerce Application | Cloud & DevOps Deployment Project

ShopSphere is a full-stack e-commerce application developed to gain hands-on experience in application development, Linux administration, web server configuration, database integration, deployment, and infrastructure operations.

The project is being developed in multiple stages, starting with a self-hosted Ubuntu deployment and progressing toward AWS cloud infrastructure.

## Project Overview

ShopSphere provides an e-commerce experience with product browsing, shopping cart functionality, customer profiles, and order management.

**Current milestone:** Stage 1 – Self-Hosted Deployment on Ubuntu.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, TypeScript |
| Backend | Python, FastAPI |
| Application Server | Uvicorn |
| Database | PostgreSQL |
| Web Server / Reverse Proxy | Nginx |
| Authentication | Supabase Auth |
| Operating System | Ubuntu Linux |
| Version Control | Git and GitHub |

## System Architecture – Stage 1

                 Customer Browser
                        |
                        | HTTP
                        v
                 Nginx Web Server
                    Port 80
                        |
              +---------+---------+
              |                   |
              v                   v
       React Frontend        API Requests
       Static Build               |
                                  v
                           FastAPI / Uvicorn
                            127.0.0.1:8000
                                  |
                                  v
                             PostgreSQL
                              Port 5432

                 Supabase Auth
                 External Service

### Visual Architecture Diagram

![ShopSphere Stage 1 Deployment Architecture](docs/architecture/stage-1-self-hosted-architecture.png)

### Architecture Explanation

1. **Nginx:** Serves the production frontend and acts as a reverse proxy for backend API requests.
2. **React Frontend:** Provides the customer-facing e-commerce interface.
3. **FastAPI:** Handles backend API requests, authentication verification, product operations, profiles, and orders.
4. **PostgreSQL:** Stores application data locally.
5. **Supabase Auth:** Provides external user authentication.

## Project Screenshots

The following screenshots demonstrate the actual application and deployment work completed in Stage 1.

### 1. Application Interface

**ShopSphere Homepage**

![ShopSphere Homepage](docs/screenshots/01-shopsphere-homepage.webp)

**Product Catalogue**

![Product Catalogue](docs/screenshots/02-product-catalogue.webp)

**Shopping Bag**

![Shopping Bag](docs/screenshots/03-shopping-bag.webp)

**Order Confirmation**

![Order Confirmation](docs/screenshots/04-order-confirmation-demo-mode.webp)

Note: Payment is currently in demo mode. No real payment was collected.

### 2. Infrastructure and Deployment Evidence

**Nginx Configuration and API Verification**

![Nginx Configuration](docs/screenshots/05-nginx-configuration-and-api-verification.webp)

**FastAPI Application Logs**

![FastAPI Logs](docs/screenshots/06-fastapi-application-logs.webp)

**Nginx, PostgreSQL and Uvicorn Status**

![Infrastructure Status](docs/screenshots/07-nginx-postgresql-and-uvicorn-status.webp)

## Stage 1 – Completed Work

- Set up the application on Ubuntu Linux.
- Configured PostgreSQL for local application data.
- Built the frontend production bundle.
- Configured Nginx to serve frontend static files.
- Configured Nginx reverse proxy to forward API requests to FastAPI.
- Ran FastAPI using Uvicorn on localhost.
- Verified backend health endpoints.
- Tested API communication through Nginx.
- Troubleshot API routing and database connectivity.
- Configured and verified the local deployment.
- Published project source code and deployment evidence to GitHub.

## Testing and Verification

Backend automated test results:

**76 tests passed.**

Additional verification completed:

- Frontend TypeScript type checking.
- Frontend linting.
- Production build.
- Nginx configuration validation.
- Backend health endpoint checks.
- PostgreSQL connectivity checks.
- API response verification through Nginx.

## Running the Project Locally

### Prerequisites

- Ubuntu Linux
- Python
- Node.js and npm
- PostgreSQL
- Nginx

### Backend Setup

Create and activate a Python virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install backend dependencies:

```bash
pip install -r backend/requirements.txt
```

Configure the required environment variables using `backend/.env.example` as a reference.

Start the backend:

```bash
PYTHONPATH=backend uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

### Frontend Setup

Install dependencies:

```bash
npm install
```

Configure frontend environment variables using `.env.example` as a reference.

Start the development server:

```bash
npm run dev
```

For the production build:

```bash
npm run build
```

### Self-Hosted Access

The Stage 1 production frontend is served through Nginx.

```text
http://127.0.0.1
```

The backend runs locally at:

```text
http://127.0.0.1:8000
```

For database setup, migrations, and detailed configuration, refer to [Backend Documentation](backend/README.md).

## Project Roadmap

| Stage | Objective | Status |
|---|---|---|
| Stage 1 | Self-hosted deployment on Ubuntu | Completed |
| Stage 2 | Integrate AWS cloud services | Planned |
| Stage 3 | Deploy application on AWS | Planned |
| Stage 4 | CI/CD, monitoring, security and scalability | Planned |

## Learning Outcomes

This project provides hands-on experience with:

- Linux server administration.
- Nginx web server configuration.
- Reverse proxy architecture.
- FastAPI backend operations.
- PostgreSQL database connectivity.
- Application deployment and troubleshooting.
- API health checks and verification.
- Git and GitHub version control.

## Current Deployment Scope

Stage 1 is a local self-hosted deployment on Ubuntu.

It is not yet an AWS-hosted production deployment. AWS integration, cloud hosting, automated CI/CD, and advanced infrastructure monitoring are planned for subsequent stages.

## Author

**Ashwanth C**

Electronics and Communication Engineering Graduate | Aspiring Cloud Engineer

**GitHub:** [AshwanthC69](https://github.com/AshwanthC69)

---

*Building practical cloud engineering skills through real-world projects, hands-on deployment, and continuous learning.*
