# <img src="connectify/src/assets/logo.png" alt="Connectify" width="35" /> Connectify

Connectify is a modern, real-time peer-to-peer video calling and contact connection web application. Originally developed on a MERN architecture, it has been fully migrated to a robust, high-performance **React + FastAPI + PostgreSQL** stack.

---

## 🛠 Technology Stack

### Frontend
- **Framework**: [React 18](https://react.dev/) + [Vite](https://vitejs.dev/)
- **Language**: [TypeScript](https://www.typescriptlang.org/)
- **Styling**: [Tailwind CSS](https://tailwindcss.com/)
- **State Management**: [Recoil](https://recoiljs.org/)
- **Components & UI**: [NextUI](https://nextui.org/), [Chakra UI](https://chakra-ui.com/), [Framer Motion](https://www.framer.com/motion/)
- **Networking**: Centralized Axios HTTP client with cookie authentication and session restoration

### Backend
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) (Asynchronous Python 3.12)
- **Data Validation & Schemas**: [Pydantic v2](https://docs.pydantic.dev/)
- **ORM**: [SQLAlchemy 2.0](https://www.sqlalchemy.org/) (Async Engine)
- **Database Driver**: [asyncpg](https://github.com/MagicStack/asyncpg) (PostgreSQL) / [aiosqlite](https://github.com/omnilib/aiosqlite) (Testing & Local fallback)
- **Database Migrations**: [Alembic](https://alembic.sqlalchemy.org/)
- **Authentication**: JWT in HTTP-only, SameSite Secure cookies + Database-backed Revocable Refresh Sessions
- **Password Security**: [Argon2id](https://tools.ietf.org/html/rfc9106) (`argon2-cffi`) with transparent verification and auto-rehash for legacy bcrypt hashes
- **Real-Time WebRTC Signaling**: FastAPI Native WebSockets
- **Testing**: [Pytest](https://pytest.org/) + [HTTPX](https://www.encode.io/httpx/)

### Database & Architecture
- **Relational Database**: [PostgreSQL 16](https://www.postgresql.org/) or [SQLite](https://www.sqlite.org/) (native async fallback via aiosqlite)
- **Architecture**: Decoupled FastAPI backend and React/Vite frontend

---

## 📋 Features

1. **User Authentication & Session Management**:
   - Secure registration and login with input validation.
   - Argon2id password hashing with bcrypt backward-compatibility.
   - JWT access tokens stored in HTTP-only, SameSite cookies.
   - Database-tracked revocable session records for secure multi-device logout.
   - Automatic session restoration on browser refresh.
2. **User Discovery & Contacts**:
   - Email-based user search.
   - Connection request workflow (send, view incoming, view outgoing, accept, reject, cancel).
   - Relational database constraints preventing duplicate or self-directed connection requests.
   - Bidirectional contact relationship establishment upon request acceptance.
3. **Peer-to-Peer Audio/Video Calling (WebRTC)**:
   - Direct peer-to-peer media streaming using the browser's WebRTC implementation.
   - Camera and microphone access controls.
   - Incoming call ringtone and interactive answer/reject modal.
   - Live call controls (mute audio, stop video, end call).
   - Automatic cleanup of media streams, peer connections, and remote tracks.
4. **Real-Time Signaling (FastAPI WebSockets)**:
   - Authenticated WebSocket connections via cookies, headers, or query tokens.
   - Dynamic peer routing for SDP Offers, SDP Answers, ICE Candidates, Call Rejection, and Call End events.
   - Offline recipient detection with immediate notification to caller.
   - Disconnect handling and resource cleanup.

---

## 🚀 Getting Started

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** and **npm**
- **PostgreSQL 15+** *(optional — SQLite is supported out of the box with zero setup)*

---

### 1. Backend Setup (FastAPI)

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Create and activate a Python virtual environment:
   ```bash
   # Create virtual environment
   python -m venv .venv

   # Activate virtual environment
   # On Windows:
   .venv\Scripts\activate
   # On Linux/macOS:
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -e .[dev]
   ```

4. Configure environment variables:
   ```bash
   # Windows PowerShell:
   Copy-Item .env.example .env
   # Linux/macOS:
   cp .env.example .env
   ```
   *Note: By default, `DATABASE_URL` uses PostgreSQL. If you want zero setup with SQLite, set `DATABASE_URL=sqlite+aiosqlite:///./connectify.db` in `.env`.*

5. Run database migrations:
   ```bash
   python -m alembic upgrade head
   ```

6. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   - API Documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Health Check: [http://localhost:8000/health](http://localhost:8000/health)

---

### 2. Frontend Setup (React + Vite)

1. Open a new terminal and navigate to the frontend directory:
   ```bash
   cd connectify
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Configure environment variables:
   ```bash
   # Windows PowerShell:
   Copy-Item .env.example .env
   # Linux/macOS:
   cp .env.example .env
   ```

4. Start the Vite development server:
   ```bash
   npm run dev
   ```
   Open [http://localhost:5173](http://localhost:5173) in your browser.

---

## 🧪 Testing

### Backend Automated Test Suite
The backend includes automated tests covering authentication, password hashing, session revocation, user discovery, connection requests, and WebSocket signaling:

```bash
cd backend
python -m pytest tests -v
```

### Frontend Build & Lint Verification
```bash
cd connectify
npm run build
```

---

## 🗄 Database Migrations (Alembic)

Alembic handles all relational schema changes:

```bash
cd backend

# Apply latest migrations
python -m alembic upgrade head

# Create a new migration after editing models
python -m alembic revision --autogenerate -m "describe_changes"

# Roll back one migration
python -m alembic downgrade -1
```

---


## 🌐 WebRTC STUN & TURN Configuration

WebRTC establishes direct peer-to-peer connections.
- **STUN**: Google STUN servers (`stun:stun1.l.google.com:19302`) are configured by default for public NAT discovery.
- **TURN**: In restrictive network environments (symmetric NATs, mobile cellular networks, or corporate firewalls), media cannot be routed directly without a TURN relay server. Configure TURN credentials in `.env`:
  ```env
  TURN_SERVERS=turn:your-turn-server.com:3478
  TURN_USERNAME=your_username
  TURN_CREDENTIAL=your_password
  ```

---

## 🚀 Pushing to GitHub

To push this codebase to your own GitHub repository:

1. **Verify your local git status**:
   ```bash
   git status
   ```

2. **Stage all changes**:
   ```bash
   git add .
   ```

3. **Commit your changes**:
   ```bash
   git commit -m "chore: remove docker dependencies and configure direct setup"
   ```

4. **Add or update your remote URL**:
   ```bash
   # If setting a new remote:
   git remote set-url origin https://github.com/<your-username>/<your-repo-name>.git
   # Or if adding remote for the first time:
   # git remote add origin https://github.com/<your-username>/<your-repo-name>.git
   ```

5. **Push to GitHub**:
   ```bash
   git branch -M main
   git push -u origin main
   ```
