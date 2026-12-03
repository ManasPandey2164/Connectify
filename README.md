# <img src="connectify/src/assets/logo.png" alt="Connectify" width="35" /> Connectify

Connectify is a real-time communication and contact connection web application featuring peer-to-peer audio/video calling and messaging.

Originally developed using the MERN stack, the project has been migrated to a **React + FastAPI + PostgreSQL** architecture for improved performance, maintainability and scalability.

---

## Features

### 1. Authentication & Session Management
- Secure user registration and login with input validation.
- Argon2id password hashing with backward compatibility for legacy bcrypt hashes.
- JWT authentication using HTTP-only, SameSite cookies.
- Database-backed refresh sessions with revocation support.
- Automatic session restoration after browser refresh.

### 2. User Discovery & Contacts
- Search for users using their email addresses.
- Send, view, accept, reject and cancel connection requests.
- Prevent duplicate and self-directed connection requests.
- Establish bidirectional contact relationships upon acceptance.

### 3. Real-Time Messaging
- Real-time communication using WebSocket connections.
- Authenticated connections with user-specific socket management.
- Connection handling across multiple tabs and devices.
- Message communication between connected users.

### 4. Peer-to-Peer Audio/Video Calling
- Direct peer-to-peer media streaming using WebRTC.
- Camera and microphone access controls.
- Incoming call notifications with ringtone and answer/reject options.
- Live call controls: mute microphone, toggle camera and end call.
- Automatic cleanup of media streams and peer connections.

### 5. WebSocket Signaling
- FastAPI-native WebSocket communication.
- Authenticated WebSocket connections.
- SDP offer/answer and ICE candidate exchange.
- Call rejection and call termination events.
- Offline recipient detection and connection cleanup.

---

## Technology Stack

### Frontend
| Technology | Purpose |
|---|---|
| React 18 | UI framework |
| TypeScript | Type safety |
| Vite | Development server and build tool |
| Tailwind CSS | Styling |
| Recoil | State management |
| NextUI & Chakra UI | UI components |
| Framer Motion | Animations |
| Axios | HTTP communication |

### Backend
| Technology | Purpose |
|---|---|
| Python 3.12 | Backend language |
| FastAPI | Asynchronous API framework |
| Pydantic v2 | Data validation |
| SQLAlchemy 2.0 | Async ORM |
| asyncpg | PostgreSQL driver |
| aiosqlite | SQLite async driver |
| Alembic | Database migrations |
| JWT | Authentication |
| Argon2id | Password hashing |
| WebSockets | Real-time communication |
| Pytest & HTTPX | Automated testing |

### Database & Architecture
- **PostgreSQL 16:** Primary relational database.
- **SQLite:** Supported alternative for local development and testing.
- **Architecture:** Decoupled React/Vite frontend and FastAPI backend.

---

## Getting Started

### Prerequisites

- Python 3.12+
- Node.js 20+
- npm
- PostgreSQL 15+ (optional if using SQLite)

### 1. Clone the Repository

```bash
git clone https://github.com/ManasPandey2164/Connectify.git
cd Connectify
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create and activate a virtual environment:

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
python -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -e ".[dev]"
```

Configure environment variables:

```powershell
# Windows
Copy-Item .env.example .env
```

```bash
# Linux/macOS
cp .env.example .env
```

Update the database credentials and `SECRET_KEY` in `.env`.

By default, the application uses PostgreSQL. To use SQLite instead, configure:

```env
DATABASE_URL=sqlite+aiosqlite:///./connectify.db
```

Run database migrations:

```bash
python -m alembic upgrade head
```

Start the backend server:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend endpoints:

- **API:** http://localhost:8000
- **Swagger Documentation:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

### 3. Frontend Setup

Open a new terminal from the project root:

```bash
cd connectify
```

Install dependencies:

```bash
npm install
```

Start the Vite development server:

```bash
npm run dev
```

Open the application:

http://localhost:5173

---

## Database Migrations

Connectify uses Alembic to manage database schema changes.

Apply existing migrations:

```bash
cd backend
python -m alembic upgrade head
```

Generate a new migration after modifying database models:

```bash
python -m alembic revision --autogenerate -m "describe_changes"
```

Roll back the latest migration:

```bash
python -m alembic downgrade -1
```

---

## Testing

### Backend Tests

The backend test suite covers authentication, password hashing, session management, user discovery, connection requests and WebSocket functionality.

Run the tests:

```bash
cd backend
python -m pytest tests -v
```

### Frontend Build

Verify the frontend production build:

```bash
cd connectify
npm run build
```

---

## WebRTC Configuration

Connectify uses WebRTC for peer-to-peer audio and video communication.

- **STUN:** Google's public STUN servers are configured for NAT discovery.
- **TURN:** A TURN relay server can be configured for networks where direct peer-to-peer connections are unavailable.

Configure TURN credentials in the backend `.env` file when required:

```env
TURN_SERVERS=turn:your-turn-server.com:3478
TURN_USERNAME=your_username
TURN_CREDENTIAL=your_password
```

---

## Security

- Passwords are hashed using Argon2id.
- Authentication uses HTTP-only cookies.
- Refresh sessions are stored in the database and support revocation.
- WebSocket connections require authentication.
- Environment variables and credentials should never be committed to version control.
- Production deployments should use HTTPS, secure cookies and strong secret keys.

---

## License

No license has been specified yet.