# Database design

FinChat keeps users, logins, each user's company profile and saved chats in a SQLite database. The code is in [`src/accounts`](../src/accounts/).

## ER diagram

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o| company_profiles : has
    users ||--o{ conversations : has
    conversations ||--o{ messages : has

    users {
        INTEGER id PK
        TEXT name
        TEXT email UK
        TEXT password_hash
        TEXT created_at
    }
    sessions {
        TEXT token_hash PK
        INTEGER user_id FK
        TEXT created_at
        TEXT expires_at
    }
    company_profiles {
        INTEGER user_id PK, FK
        TEXT company_name
        TEXT sector
        TEXT stage
        INTEGER team_size
        INTEGER founding_year
        TEXT fx_exposure
        REAL cash_floor
        TEXT notes
        TEXT updated_at
    }
    conversations {
        INTEGER id PK
        INTEGER user_id FK
        TEXT title
        TEXT created_at
        TEXT updated_at
    }
    messages {
        INTEGER id PK
        INTEGER conversation_id FK
        TEXT question
        TEXT answer
        TEXT created_at
    }
```

- A user can have many sessions (logged in on more than one browser), one company profile, and many conversations.
- A conversation has many messages. Each message is a question and its answer.
- Deleting a user deletes everything that belongs to them (`ON DELETE CASCADE`).

## Tables

| Table | Columns | Notes |
| --- | --- | --- |
| users | id, name, email, password_hash, created_at | email is unique and saved in lowercase |
| sessions | token_hash, user_id, created_at, expires_at | a session lasts 7 days |
| company_profiles | user_id, company_name, sector, stage, team_size, founding_year, fx_exposure, cash_floor, notes, updated_at | one row per user, same fields as the dashboard profile |
| conversations | id, user_id, title, created_at, updated_at | title is the first question |
| messages | id, conversation_id, question, answer, created_at | answer is the chat reply as JSON, so a saved chat shows the same as a live one |

## Storage

- **File:** `.local/accounts.sqlite`, which git ignores. Change it with `RAG_ACCOUNTS_DB`.
- **Creation:** the server creates the tables on start-up when login is on.
- **Indexes:** on `sessions(user_id)`, `conversations(user_id, updated_at)` and `messages(conversation_id, id)`.

## Security

- **Passwords:** hashed with PBKDF2-SHA256 (600,000 rounds) and a random salt. The password itself is never saved.
- **Sessions:**
  - The browser gets a random token in an `HttpOnly`, `SameSite=Strict` cookie.
  - The database only keeps the token's SHA-256 hash.
  - Logging out deletes the session.
- **Errors:** a wrong email and a wrong password get the same error.
- **Protected routes:** when login is on, every page and API needs a session, except the login page, `/api/auth/*` and static files.
- **Privacy:** chat queries always check the user id, so one user gets 404 for another user's chat.
- **Other sites:** requests that change data from another site are refused.

## API

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `/api/auth/register` | Create an account and log in |
| POST | `/api/auth/login` | Log in |
| POST | `/api/auth/logout` | Log out |
| GET | `/api/auth/me` | Current user |
| GET, PUT | `/api/account/profile` | Read or save the company profile |
| GET, POST | `/api/account/conversations` | List chats or start one |
| GET | `/api/account/conversations/{id}` | Load a chat |
| POST | `/api/account/conversations/{id}/messages` | Save a question and answer |

## Settings

| Variable | Default | Meaning |
| --- | --- | --- |
| `RAG_REQUIRE_LOGIN` | `1` | `0` turns login off |
| `RAG_ACCOUNTS_DB` | `.local/accounts.sqlite` | Database file |

Tests are in [`tests/test_auth.py`](../tests/test_auth.py).
