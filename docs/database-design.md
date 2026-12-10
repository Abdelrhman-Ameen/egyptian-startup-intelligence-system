# Database design

FinChat uses Firebase for accounts. Firebase Authentication holds users and their passwords. Cloud Firestore holds each user's company profile and saved chats. The code is in [`src/accounts`](../src/accounts/).

## ER diagram

This is the logical design: the entities and how they relate.

```mermaid
erDiagram
    users ||--o| company_profiles : has
    users ||--o{ conversations : has
    conversations ||--o{ messages : has

    users {
        TEXT uid PK
        TEXT name
        TEXT email UK
        TEXT created_at
    }
    company_profiles {
        TEXT uid PK, FK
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
        TEXT id PK
        TEXT uid FK
        TEXT title
        TEXT created_at
        TEXT updated_at
    }
    messages {
        TEXT id PK
        TEXT conversation_id FK
        TEXT question
        TEXT answer
        TEXT created_at
    }
```

- A user has one company profile and many conversations.
- A conversation has many messages. Each message is a question and its answer.
- Passwords and login sessions are not in this design: Firebase Authentication keeps them.

## How it is stored in Firestore

Firestore stores documents inside collections. The design above maps to this layout:

| Path | Fields | Notes |
| --- | --- | --- |
| `users/{uid}` | name, email, created_at, profile, profile_updated_at | `uid` is the Firebase Authentication user id; `profile` holds the company profile fields |
| `users/{uid}/conversations/{id}` | title, created_at, updated_at | title is the first question |
| `users/{uid}/conversations/{id}/messages/{id}` | question, answer, created_at | answer is the chat reply as JSON text, so a saved chat shows the same as a live one |

- **Ownership:** every conversation sits under its user's document, so a user can only reach their own chats.
- **Order:** chats are listed by `updated_at`, newest first; messages by `created_at`.
- **Profile in the user document:** one profile per user, always read together with the user, so it does not need its own collection.

## Security

- **Passwords:** handled by Firebase Authentication. The app never stores them.
- **Sessions:**
  - After login the server exchanges the Firebase ID token for a Firebase session cookie (7 days).
  - The cookie is `HttpOnly` and `SameSite=Strict`.
  - Logging out revokes the user's tokens. Account data checks for revoked sessions.
- **Errors:** a wrong email and a wrong password get the same error.
- **Firestore rules:** production mode, so browsers cannot read or write the database. Only the server, through the Admin SDK and its service account, can.
- **Secrets:** the service account file stays in `.local/`, which git ignores.
- **Protected routes:** when login is on, every page and API needs a session, except the login page, `/api/auth/*` and static files.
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
| `FIREBASE_WEB_API_KEY` | none | The web app's `apiKey` from the Firebase project settings |
| `FIREBASE_CREDENTIALS` | `.local/firebase-service-account.json` | Service account key file |

Tests are in [`tests/test_auth.py`](../tests/test_auth.py). They use in-memory stand-ins for Firebase ([`tests/firebase_fakes.py`](../tests/firebase_fakes.py)), so they run offline.
