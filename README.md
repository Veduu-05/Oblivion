# OBLIVION

A platform where verified companies post industrial challenges, and students, developers and engineers send proposals to solve them.

## Where to start

- **Put it online:** [docs/DEPLOY_ON_RENDER.md](docs/DEPLOY_ON_RENDER.md)
- **Change the code:** [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)
- **How each feature behaves:** [docs/FEATURES.md](docs/FEATURES.md)

## What is in this folder

```
oblivion/
├── apps/
│   ├── web/                 Website: Next.js, React, TypeScript, Tailwind CSS, three.js
│   │   ├── app/             Pages, one folder per address
│   │   ├── components/      Forms, buttons, the 3D machine, the wordmark
│   │   └── lib/             Shared helpers and types
│   └── api/                 API: FastAPI, SQLAlchemy, LangChain, scikit-learn
│       ├── app/
│       │   ├── routes/      Accounts, challenges, proposals, workspaces, reports, admin
│       │   ├── ai/          Search, assistant, category hints
│       │   └── core/        Settings, database, security, email, limits
│       ├── migrations/      Database changes, in order
│       ├── tests/           Automatic tests
│       └── evals/           Quality measurements for search and the assistant
├── deploy/start.sh          What the container runs when it starts
├── docs/                    Guides
├── Dockerfile               Builds the website and the API into one image
├── render.yaml              Tells Render what to create
├── docker-compose.yml       The same site on your own computer
└── .github/workflows/       Checks that run on GitHub after every push
```

## Try it on your computer

With Docker Desktop installed, run this in this folder:

```
docker compose up --build
```

Open http://localhost:3000. To add sample companies and challenges, run this in a second terminal:

```
docker compose exec app python -m app.seed
```

The sample accounts and their password are in `apps/api/.env.example`. Emails are printed in the first terminal instead of being sent. Without Docker, follow [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).
