# QBStandalone - QuickBooks Invoice Management System

A comprehensive full-stack invoice management system with QuickBooks integration, featuring automated invoice preview generation, multi-level approval workflows, and seamless QuickBooks synchronization.

## 🏗️ Architecture Overview

### Backend (FastAPI)
- **Framework**: FastAPI with async/await support
- **Database**: Dual database architecture (PostgreSQL + External DB)
- **Caching**: Redis for session management and token storage
- **Integration**: QuickBooks OAuth2 API integration
- **AI/ML**: vLLM integration for MCP (Master Client Policy) interpretation
- **Monitoring**: Prometheus metrics and structured logging
- **Authentication**: JWT-based with secure token management

### Frontend (React + TypeScript)
- **Framework**: React 18 with TypeScript
- **Build Tool**: Vite for fast development and optimized builds
- **Styling**: Tailwind CSS for modern, responsive design
- **State Management**: React Query for server state and caching
- **Routing**: React Router for SPA navigation
- **API Client**: Axios with interceptors for error handling

### Infrastructure
- **Containerization**: Docker with multi-stage builds
- **Orchestration**: Docker Compose for development and deployment
- **Reverse Proxy**: Nginx for production routing
- **Database**: PostgreSQL with Redis caching layer

## 🚀 Key Features

### Invoice Workflow (Preview → Approval → Generation)
1. **Invoice Preview Creation**
   - Automated generation from transaction data
   - MCP rule interpretation using vLLM
   - Line item calculation and validation
   - Client-specific billing rules application

2. **Multi-Level Approval Workflow**
   - Configurable approval hierarchies
   - Role-based approval permissions
   - Audit trail for all approval actions
   - Bulk approval capabilities

3. **QuickBooks Integration**
   - OAuth2 authentication flow
   - Automatic token refresh
   - Invoice synchronization
   - Real-time status updates

### Additional Features
- **Real-time Health Monitoring**: System health checks and metrics
- **Comprehensive Logging**: Structured logging with request tracing
- **Error Handling**: Graceful error recovery and user feedback
- **Responsive Design**: Mobile-first UI design
- **Security**: CORS protection, security headers, and input validation

## 📁 Project Structure

```
QBStandalone/
├── app/                          # Backend application
│   ├── api/                      # REST API endpoints
│   │   ├── health.py            # Health check endpoints
│   │   ├── quickbooks/          # QuickBooks OAuth endpoints
│   │   └── invoicing/           # Invoice management APIs
│   │       ├── preview.py       # Invoice preview operations
│   │       ├── approval.py      # Approval workflow
│   │       └── generation.py    # Invoice generation
│   ├── services/                # Business logic layer
│   │   ├── quickbooks/          # QuickBooks integration
│   │   ├── invoicing/           # Invoice processing
│   │   └── transactions/        # Transaction handling
│   ├── models/                  # Database models
│   ├── database/                # Database configuration
│   ├── config/                  # Application settings
│   └── monitoring/              # Metrics and monitoring
├── frontend/                    # React frontend application
│   ├── src/
│   │   ├── components/          # Reusable UI components
│   │   │   ├── layout/         # Navigation, header, layout
│   │   │   ├── invoicing/      # Invoice-specific components
│   │   │   └── common/         # Shared components
│   │   ├── pages/              # Page components
│   │   │   ├── Dashboard.tsx   # Main dashboard
│   │   │   ├── InvoicePreviews.tsx
│   │   │   ├── PendingApprovals.tsx
│   │   │   └── QuickBooksIntegration.tsx
│   │   ├── api/                # API client and types
│   │   ├── hooks/              # Custom React hooks
│   │   └── utils/              # Utility functions
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
├── docker-compose.yml           # Container orchestration
├── Dockerfile                   # Backend container
├── frontend/Dockerfile          # Frontend container
├── requirements.txt             # Python dependencies
├── alembic/                     # Database migrations
└── README.md                    # This file
```

## 🛠️ Setup Instructions

### Prerequisites
- Docker and Docker Compose
- Python 3.11+ (for local development)
- Node.js 18+ (for frontend development)
- PostgreSQL (if running locally)
- Redis (if running locally)

### Environment Configuration

1. **Copy environment template**:
   ```bash
   cp .env.example .env
   ```

2. **Configure required environment variables**:
   ```bash
   # Database Configuration
   UFLOW_DB_PASSWORD=your_secure_password
   
   # Security Keys
   SECRET_KEY=your_32_character_secret_key_here
   ENCRYPTION_KEY=your_32_character_encryption_key
   
   # QuickBooks Integration
   QUICKBOOKS_CLIENT_ID=your_quickbooks_app_id
   QUICKBOOKS_CLIENT_SECRET=your_quickbooks_app_secret
   QUICKBOOKS_REDIRECT_URI=http://localhost:8000/api/quickbooks/callback
   
   # External Database (for transaction data)
   EXTERNAL_DB_HOST=your_external_db_host
   EXTERNAL_DB_NAME=your_external_db_name
   EXTERNAL_DB_USER=your_external_db_user
   EXTERNAL_DB_PASSWORD=your_external_db_password
   
   # LLM Service (for MCP interpretation)
   LLM_SERVICE_URL=http://your-vllm-service:8000
   LLM_API_KEY=your_llm_api_key
   
   # CORS Configuration
   CORS_ORIGINS=http://localhost:3000,http://localhost:5173
   ```

### Docker Deployment (Recommended)

1. **Start all services**:
   ```bash
   docker-compose up -d
   ```

2. **View logs**:
   ```bash
   docker-compose logs -f uflow-invoicing
   ```

3. **Access the application**:
   - Frontend: http://localhost:80
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs
   - Health Check: http://localhost:8000/api/v1/health

### Local Development Setup

#### Backend Setup
1. **Create virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run database migrations**:
   ```bash
   alembic upgrade head
   ```

4. **Start the backend server**:
   ```bash
   python main.py
   ```

#### Frontend Setup
1. **Install dependencies**:
   ```bash
   cd frontend
   npm install
   ```

2. **Start development server**:
   ```bash
   npm run dev
   ```

3. **Access frontend**: http://localhost:5173

## 📋 Invoice Workflow Guide

### 1. Invoice Preview Creation
- Navigate to **Invoice Previews** → **Create New**
- Select client and transactions to invoice
- Choose applicable interpreted billing rule
- Review generated line items and calculations
- Save as draft or submit for approval

### 2. Approval Process
- **Pending Approvals** page shows invoices awaiting review
- Approvers can view detailed calculations and line items
- Actions available: Approve, Reject, Request Changes, Escalate
- Approval history maintains complete audit trail

### 3. QuickBooks Integration
- **QuickBooks Integration** page manages connection status
- OAuth flow handles secure authentication
- Approved invoices automatically sync to QuickBooks
- Real-time status updates show sync progress

### 4. Dashboard Overview
- System health and connection status
- Recent invoice activity
- Pending approval counts
- Quick action buttons for common tasks

## 🔧 API Documentation

### Core Endpoints

#### Health & Status
- `GET /api/v1/health` - System health check
- `GET /api/v1/health/detailed` - Detailed health status
- `GET /metrics` - Prometheus metrics

#### Invoice Previews
- `POST /api/invoicing/previews` - Create invoice preview
- `GET /api/invoicing/previews` - List invoice previews
- `GET /api/invoicing/previews/{id}` - Get specific preview
- `PUT /api/invoicing/previews/{id}` - Modify preview
- `DELETE /api/invoicing/previews/{id}` - Cancel preview

#### Approval Workflow
- `POST /api/invoicing/approval/submit/{preview_id}` - Submit for approval
- `POST /api/invoicing/approval/approve/{preview_id}` - Approve invoice
- `POST /api/invoicing/approval/reject/{preview_id}` - Reject invoice
- `GET /api/invoicing/approval/pending` - Get pending approvals

#### QuickBooks Integration
- `GET /api/quickbooks/auth/url` - Get OAuth authorization URL
- `POST /api/quickbooks/auth/callback` - Handle OAuth callback
- `GET /api/quickbooks/status` - Check connection status
- `POST /api/quickbooks/sync/{invoice_id}` - Sync specific invoice

### Interactive API Documentation
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 🔍 Monitoring & Troubleshooting

### Health Monitoring
- **Application Health**: `/api/v1/health`
- **Database Connectivity**: Automatic health checks
- **QuickBooks Connection**: Real-time status monitoring
- **Redis Cache**: Connection and performance metrics

### Logging
- **Structured Logging**: JSON format with request tracing
- **Log Levels**: Configurable (DEBUG, INFO, WARNING, ERROR)
- **Log Files**: Available in `logs/` directory (development)
- **Container Logs**: `docker-compose logs -f [service_name]`

### Common Issues

#### Database Connection Issues
```bash
# Check database status
docker-compose ps postgres
docker-compose logs postgres

# Reset database
docker-compose down -v
docker-compose up -d postgres
```

#### QuickBooks Integration Issues
- Verify OAuth credentials in environment variables
- Check redirect URI matches QuickBooks app configuration
- Review QuickBooks connection status in dashboard

#### Frontend Build Issues
```bash
# Clear node modules and reinstall
cd frontend
rm -rf node_modules package-lock.json
npm install

# Check for TypeScript errors
npm run type-check
```

## 🚀 Deployment

### Production Deployment
1. **Configure production environment variables**
2. **Set up SSL certificates** (recommended)
3. **Configure reverse proxy** (Nginx configuration included)
4. **Set up monitoring** (Prometheus + Grafana recommended)
5. **Configure backup strategy** for PostgreSQL

### Scaling Considerations
- **Database**: Consider read replicas for high-traffic scenarios
- **Redis**: Cluster setup for high availability
- **Application**: Horizontal scaling with load balancer
- **Frontend**: CDN deployment for static assets

## 🤝 Development Workflow

### Code Quality
- **Backend**: Black formatting, isort imports, mypy type checking
- **Frontend**: ESLint + Prettier, TypeScript strict mode
- **Testing**: pytest for backend, Jest/React Testing Library for frontend

### Git Workflow
1. Create feature branch from `main`
2. Implement changes with tests
3. Run quality checks locally
4. Submit pull request with description
5. Code review and merge

### Database Migrations
```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback migration
alembic downgrade -1
```

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

For technical support or questions:
- **Documentation**: Check this README and API docs
- **Issues**: Create GitHub issue with detailed description
- **Email**: support@traycer.ai

## 🙏 Acknowledgments

- **FastAPI**: Modern, fast web framework for building APIs
- **React**: A JavaScript library for building user interfaces
- **QuickBooks API**: Intuit QuickBooks integration platform
- **vLLM**: High-throughput and memory-efficient LLM serving
- **Docker**: Containerization platform for consistent deployments

---

**Version**: 1.0.0  
**Last Updated**: 2024  
**Maintained by**: Traycer.AI Team