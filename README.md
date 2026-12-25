# OBLIVION

A platform where verified companies post industrial challenges, and students, developers and engineers send proposals to solve them.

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



