# MOD-SA UI bible

Dec 11, 2026 · @min

Design rules, pages and routes for the MOD-SA chatbot at KMUTT Student Affairs. Open choices wait on your answers.

## Brand and color

KMUTT's own corporate identity page gives three colors for websites and applications: yellow, orange and blue grey ([KMUTT Corporate Identity](https://www.kmutt.ac.th/en/corporate_identity/colors)). MOD-SA should build on these, so it reads as a KMUTT service.

| Role | KMUTT value | Contrast on white | Use in MOD-SA |
| --- | --- | --- | --- |
| Orange | `#FA4616` | about 3.5:1 | Buttons, icons, large headings; not body text |
| Yellow | `#FFC72C` | about 1.6:1 | Accents, highlights; text on it must be dark |
| Blue grey | `#7B8189` | about 3.9:1 | Borders, secondary icons; not body text |

The contrast figures are my own calculation and still need a check in a contrast tool. Orange and blue grey fall short of 4.5:1 for small text, so the palette needs a darker orange for links and small labels (about `#C93A10`, roughly 5:1) and a near-black ink color for body text.

Direction: clean light theme, white background, KMUTT orange as the accent, modern product feel (minimal, answer-first, like a current AI chat app). Contrast ratios below are calculated from the hex values.

| Token | Value | Use | Contrast |
| --- | --- | --- | --- |
| `bg` | `#FFFFFF` | Page background | n/a |
| `surface` | `#F7F7F8` | Sidebar, cards, composer | n/a |
| `border` | `#E3E5E8` | Dividers, input outlines | n/a |
| `ink` | `#1B1D21` | Body text | 16.9:1 on white |
| `muted` | `#5B626B` | Secondary text, timestamps | 6.2:1 on white |
| `brand` | `#FA4616` | Logo, focus ring, large accents | 3.5:1, not for small text |
| `primary` | `#D93A0F` | Button fill with white text | 4.6:1 |
| `primary-hover` | `#C93A10` | Hover, links, small orange labels | 5.1:1 on white |
| `highlight` | `#FFC72C` | Badges, selected chip, source marker | ink on it 10.8:1 |
| `slate` | `#7B8189` | Icons, disabled states | 3.9:1, decoration only |

The faculty colors in KMUTT's identity guide are not used, because MOD-SA serves the whole university. Dark mode is out of scope for the first release; the tokens are CSS variables, so it can be added later.

## Typography, spacing and components

One font family for Thai and English keeps the Thai/English toggle visually stable: IBM Plex Sans Thai (fallback Noto Sans Thai). Thai needs a taller line height than Latin text so tone marks do not collide.

| Element | Rule |
| --- | --- |
| Body text | 16 px, line height 1.7, weight 400 |
| Small text | 14 px, line height 1.6 |
| Headings | 20, 24 and 32 px, weight 600, line height 1.35 |
| Spacing | 4 px grid; steps of 4, 8, 12, 16, 24, 32, 48 |
| Corners | 12 px on cards and the composer, 8 px on buttons, full round on chips |
| Chat column | Max width 768 px, centered; full width on phones |
| Touch targets | At least 44 px high on mobile |
| Motion | 150 ms fades; text streams in without animation per word |

Components come from shadcn/ui with Tailwind, restyled with the tokens above. Chat-specific parts are built on top:

- **Message:** the user message is a right-aligned surface bubble; the bot answer is unboxed, full column width, with Markdown rendering.
- **Source card:** document name, section, and a yellow marker; one card per cited source, shown under the answer.
- **Composer:** auto-growing textarea, send button, character limit hint, Enter to send and Shift+Enter for a new line.
- **Suggestion chips:** 3–4 example questions on the welcome screen.
- **States:** typing indicator before the first token, skeleton rows in history, and plain-language errors with a retry button.
- **Feedback:** thumbs up and down under each answer, feeding the admin dashboard.
- **Header:** KMUTT logo, language toggle (TH/EN), and the sign-in or avatar menu.

## Pages

Eight screens on the Vercel frontend. Assumption: chat works without signing in, as today; signing in adds saved history. Say if chat should require login instead.

| Page | Route | What it does | Access |
| --- | --- | --- | --- |
| Welcome and chat | `/` | Welcome screen with example questions; becomes the chat once a question is sent | Public |
| Saved chat | `/c/:id` | Reopens one past conversation; sidebar lists the rest | Signed in |
| Login | `/login` | "Sign in with KMUTT account" button, then returns to the previous page | Public |
| Settings | `/settings` | Language, delete all my history, sign out | Signed in |
| About | `/about` | What MOD-SA knows, which documents, its limits, contact for Student Affairs | Public |
| FAQ | `/faq` | Common questions about the bot and about student affairs services | Public |
| Privacy | `/privacy` | What is stored, for how long, who can see it | Public |
| Admin | `/admin` | Usage, unanswered questions, feedback; sub-page `/admin/documents` to upload and reindex | Admin only |

The sidebar on `/` and `/c/:id` is a slide-over sheet on phones. Vercel needs a rewrite so every route above serves `index.html`.

## Endpoints

Everything under `/api` stays as it is: `/api/health`, `/api/chat/ask` and the planned `/api/chat/stream`. New routes live under a separate prefix, `/portal` (a placeholder name; change it before the first commit). They are a second FastAPI router in the same backend, behind the same nginx and ngrok.

| Method | Path | Purpose | Access |
| --- | --- | --- | --- |
| GET | `/portal/me` | Name, email, role of the signed-in user | Signed in |
| GET | `/portal/conversations` | List my conversations, newest first | Signed in |
| POST | `/portal/conversations` | Start a conversation, returns its id | Signed in |
| GET | `/portal/conversations/{id}` | Messages and sources of one conversation | Signed in, owner |
| POST | `/portal/conversations/{id}/messages` | Save a question and its answer after the chat call | Signed in, owner |
| PATCH | `/portal/conversations/{id}` | Rename | Signed in, owner |
| DELETE | `/portal/conversations/{id}` | Delete one conversation | Signed in, owner |
| DELETE | `/portal/me/data` | Delete all my history | Signed in |
| POST | `/portal/feedback` | Thumbs up or down on one answer | Public, rate limited |
| GET | `/portal/admin/stats` | Questions per day, no-answer rate, feedback ratio | Admin |
| GET | `/portal/admin/unanswered` | Questions that got "no verified info" | Admin |
| GET | `/portal/admin/documents` | List indexed documents | Admin |
| POST | `/portal/admin/documents` | Upload a document | Admin |
| POST | `/portal/admin/reindex` | Rebuild the index | Admin |

Rules for every `/portal` route:

- nginx gets one new `location /portal/` block with its own rate limit; the allowlist for `/api` is not edited. `CORS_ORIGINS` must also allow the `Authorization` header.
- History lives in a small database next to ChromaDB (SQLite on the VM volume at first). The browser saves messages after each answer, so a user can only alter their own history.
- Open question: the unanswered-questions list needs a log row each time the relevance gate refuses. That is a change inside the `/api` chat code, so it waits for your approval; until then the admin page can use the thumbs-down feedback only.

## Authentication

Sign in with the KMUTT Microsoft 365 account. KMUTT's Computer Center runs its university single sign-on on Microsoft accounts ([KMUTT SSO notice](https://cc.kmutt.ac.th/en/newsso.html)), and multi-factor authentication is required for those accounts from 15 December 2025 ([KMUTT MFA notice](https://cc.kmutt.ac.th/en/MFA.html)). Students already have the account, so there is no separate password to build or reset.

1. The user clicks "Sign in with KMUTT account" on `/login`.
2. The React app starts a Microsoft OpenID Connect sign-in (authorization code with PKCE, using the MSAL library) and Microsoft handles the password and MFA.
3. The app receives a token and sends it as `Authorization: Bearer` on every `/portal` call.
4. FastAPI checks the token's signature, audience, issuer and expiry against Microsoft's public keys, and reads the email and name from it.
5. Admin rights come from a list of admin emails in the VM `.env` (later an Entra group). `/api/chat/ask` stays open, so signing in is optional for chatting.

One dependency is outside your control: the Computer Center must register MOD-SA as an application in KMUTT's Microsoft tenant, which gives you a client ID and the allowed redirect URLs. Contact: ccsupport@kmutt.ac.th. A faculty-level precedent exists: SIT documents an OAuth2/JWT request process for student projects ([SIT guide](https://sit.kmutt.ac.th/wp-content/uploads/2024/07/How-to-requestand-JWT-authentication.pdf)), but I found no university-wide equivalent, so ask what process applies to Student Affairs. Until approval, develop against a personal Microsoft test tenant.

Privacy rules to settle with Student Affairs before launch: how long history is kept (suggested 90 days), a delete-my-data button, and no full chat history in server logs.

## Build order

Each phase can ship alone. Phases 1–2 need no backend change; the conversation memory and streaming work from the earlier plan fits between phases 2 and 3.

1. **Design system:** Tailwind and shadcn/ui set up, the tokens and font from this doc, logo and header, language toggle (TH/EN). Done when the existing chat looks like the new design on desktop and phone.
2. **Chat polish and static pages:** welcome screen with example chips, source cards, feedback buttons, About, FAQ and Privacy pages, Vercel route rewrite. Done when all public pages work in both languages.
3. **Portal backend:** the `/portal` router, database, nginx block, token check with a test tenant. Done when `/portal/me` rejects a bad token and accepts a good one.
4. **Login and history:** `/login`, sidebar, `/c/:id`, `/settings`, delete-my-data. Done when a signed-in user sees the same history on phone and laptop.
5. **Admin:** `/admin` stats, unanswered questions, document upload and reindex. Done when an admin can add a document and see it cited in an answer.
6. **Production sign-in:** switch to the KMUTT tenant once the Computer Center registers the app; privacy review with Student Affairs.

Open items for you: confirm the `/portal` prefix, whether chat may stay open to guests, the KMUTT logo files and usage permission (the university has a logo guideline, [CI guideline 2022](https://www.kmutt.ac.th/wp-content/uploads/pdf/CI_KMUTT-2022.pdf)), and who at Student Affairs approves the privacy wording.
