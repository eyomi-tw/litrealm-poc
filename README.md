# LitRealm - AI-Assisted LitRPG Co-Authoring Platform

An intelligent platform for collaborative creation of litRPG (literary RPG) stories, powered by AI agents.

## Architecture

- **Frontend**: React + TypeScript + Tailwind CSS + Vite
- **Backend**: Python + FastAPI + LangGraph
- **Database**: PostgreSQL
- **Cache**: Redis
- **AI**: Anthropic Claude API

## Prerequisites

- Docker and Docker Compose
- (Optional) Node.js 18+ and Python 3.11+ for local development

## Quick Start

1. **Clone the repository**
   ```bash
   cd litrealm-poc
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your ANTHROPIC_API_KEY
   ```

3. **Start all services**
   ```bash
   docker-compose up
   ```

4. **Access the application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

## Services

### PostgreSQL
- Port: 5432
- Database: litrealm
- User: litrealm
- Password: devpass (development only)

### Redis
- Port: 6379

### Backend (FastAPI)
- Port: 8000
- Auto-reload enabled in development

### Frontend (React)
- Port: 3000
- Hot module replacement enabled

## Development

### Backend Development

```bash
cd server

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run locally
python -m app.main
```

### Frontend Development

```bash
cd client

# Install dependencies
npm install

# Run locally
npm run dev
```

## Project Structure

```
litrealm-poc/
├── client/                 # React frontend
│   ├── src/
│   │   ├── components/    # React components
│   │   ├── pages/         # Page components
│   │   ├── stores/        # Zustand state stores
│   │   ├── services/      # API services
│   │   └── types/         # TypeScript types
│   └── package.json
│
├── server/                 # Python backend
│   ├── app/
│   │   ├── api/           # API endpoints
│   │   ├── services/      # Business logic
│   │   ├── models/        # Database models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── agents/        # LangGraph agents
│   │   ├── db/            # Database configuration
│   │   └── main.py        # FastAPI app
│   └── requirements.txt
│
└── docker-compose.yml      # Docker orchestration
```

## Current Status

**Milestone 1.1: Project Infrastructure Setup** ✓
- [x] Project structure created
- [x] Docker Compose configuration
- [x] FastAPI backend setup
- [x] React frontend setup
- [x] PostgreSQL database
- [x] Redis cache

**Next Steps:**
- [ ] Database models and migrations (Milestone 1.2)
- [ ] Authentication system (Milestone 1.3)
- [ ] Project and content management (Milestone 1.4)

## Troubleshooting

### Port already in use
If you get port conflicts, you can modify the ports in `docker-compose.yml`.

### Backend connection error
Make sure all services are healthy:
```bash
docker-compose ps
```

### Database connection issues
Reset the database:
```bash
docker-compose down -v
docker-compose up
```

## License

Proprietary
