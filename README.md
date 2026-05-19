# Ansible Roller

HTTP API that applies Ansible roles to target hosts. Postgres for state,
Docker Compose for the stack, Ansible itself for bootstrap.

## Quickstart

```bash
ansible-playbook ansible/up.yaml      # generate keys + .env, build, start, seed
ansible-playbook ansible/smoke.yaml   # integration test
ansible-playbook ansible/down.yaml    # stop
```

`up.yaml` is idempotent — secrets persist under `.ansible/` across cycles.

## CLI

```bash
./scripts/api.sh token                       # fresh JWT
./scripts/api.sh run <target> <role>         # trigger a run, print its id
./scripts/api.sh status [run_id]             # list runs (or one)
./scripts/api.sh logs <run_id>               # captured Ansible output
```

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/hc` | unauthenticated liveness |
| POST | `/auth/login` | JWT (HS256), short TTL |
| GET / PUT / DELETE | `/targets[/{name}]` | dedicated SSH key per target, Fernet-encrypted at rest |
| GET / PUT / DELETE | `/roles[/{name}]` | `tasks_yaml` + `depends_on` |
| POST | `/run` | 202 + run id; 409 if target busy |
| GET | `/status[/{run_id}]` | list (newest last) or one |
| GET | `/logs?run_id=...` | captured stdout from the run |

## Design

- **Per-target SSH keys.** Each target gets its own ed25519 keypair. The
  API container has zero key state at startup — only the Fernet key it
  uses to decrypt per-target credentials at run time.
- **Per-target locking.** `POST /run` claims the target atomically via
  `UPDATE … WHERE current_run_id IS NULL`. Same target serialises (409);
  different targets run in parallel.
- **Role dependency.** Roles declare `depends_on`; each `/run` resolves
  topologically with cycle detection.

## What I would improve

- **Multi-user + RBAC** — `users` table, role tiers, `/users` CRUD, `require_role` guards. Today auth is a single admin from env.
- **Configurable SSH port** — targets assumed on 22 (covers SSH + SFTP). `port` field on `Target` for non-default.
- **Schema migrations** — Alembic instead of `Base.metadata.create_all` at startup.
- **Streaming logs** — persist `run_logs` progressively + `seq_after` cursor on `/logs` for live tail.
- **Global concurrency / queue** — per-target locking only; no run queue or rate-limit.
- **Graceful shutdown** — `stop_grace_period: 30s` + SIGTERM handler in the runner to mark in-flight runs `failed` cleanly instead of leaving them `running` forever.
