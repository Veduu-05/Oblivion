# Working on the code

## Run without Docker

Needs Node 24 and Python 3.14. Use a short folder path on Windows, such as `C:\dev\oblivion`; long paths break Python packages and PostgreSQL. Run each block in its own terminal.

```
cd apps/api
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m app.dev_db
```

```
cd apps/api
.venv\Scripts\activate
copy .env.example .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

```
cd apps/web
npm install
npm run dev
```

Open http://localhost:3000. Sample accounts and their password are in `apps/api/.env.example`. API docs: http://localhost:8000/docs. Without `SMTP_HOST`, emails (confirm address, reset password) are printed in the API terminal.

## Checks

- `apps/api`: `ruff check .`, `mypy app`, `pytest` (uses and erases `oblivion_test`)
- `apps/web`: `npm run typecheck`, `npm test`, `npm run build`

Measure quality on the sample data, from `apps/api`:

```
python -m evals.retrieval    # search and passage choice, free
python -m evals.categories   # category hints, free
python -m evals.answers      # Gemini's answers, uses your Google quota
```

## Good to know

- Write migrations by hand. Indexes and constraints live only in the SQL, so `alembic revision --autogenerate` would try to drop them.
- Make an administrator: register, confirm the email, then `python -m app.make_admin person@example.com`.
- `shortcut:` comments mark known limits, such as rate limits held in one API process.
- In production the website and the API share one container (`Dockerfile`, `deploy/start.sh`), and only the website is reachable from outside.

## Hosting somewhere other than Render

- Build the `Dockerfile` and give it PostgreSQL 17 or newer with pgvector. Set `ENVIRONMENT=production`, `DATABASE_URL`, an https `WEB_ORIGIN`, the SMTP settings and `ADMIN_EMAIL`.
- Set `CLIENT_IP_HEADER` only if the host always overwrites that header itself, as Cloudflare does with `CF-Connecting-IP`. Without it all visitors share one sign-up limit, and searches aren't limited. With a header that visitors can fake, the limits can be dodged.
- A proxy in front must allow request bodies of 10 MB.
- Run one copy of the container. The limits are counted in its memory.
