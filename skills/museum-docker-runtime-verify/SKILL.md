---
name: museum-docker-runtime-verify
description: Verify a museum-image-AI Docker-local or backend API fix in the actual running Compose service, especially after quick-entry, routing, or recommendation changes.
argument-hint: "[focused unittest module or API check]"
disable-model-invocation: true
allowed-tools: Read, Grep, Bash
---

# Museum Docker runtime verification

## When to use

Use after modifying `museum-image-AI` code that is reported broken in the Docker-started local app or backend. Do not use this as a substitute for browser interaction that needs real image/EXIF context.

## Inputs / context to gather

1. Identify the reported runtime surface: Docker frontend route, backend API, or both.
2. Confirm the changed file and the focused unittest/API request that proves the reported behavior.
3. Check whether Compose uses code mounts and whether the changed process hot-reloads.

## Procedure

1. From the project root, inspect Compose service names and the actual exposed frontend/backend ports.
2. Restart the changed service when it may retain loaded code. For backend changes, use `docker compose restart backend`.
3. Run the narrow regression inside the backend container, for example: `docker compose exec -T backend python -m unittest $ARGUMENTS -v`.
4. Run the representative API request from inside `backend` if host access to `localhost:8000` is unavailable: `docker compose exec -T backend ...`.
5. For frontend changes, use the Docker-served URL and verify the reported route and selected backend state; do not rely only on Vite dev at `localhost:5173`.
6. Build frontend code with the workspace Node 24 path when Node 21 fails: `npm --prefix frontend run build` with a supported Node version.

## Efficiency plan

- Start with a focused unittest and one representative request, not the full suite.
- Cache the Compose service/port discovery for the rest of the task.
- Stop and report the boundary if the requested browser flow requires unavailable real image/EXIF context; do not relabel a structural page check as full interaction validation.

## Pitfalls and fixes

- Old API result after code edit -> service has not reloaded -> restart the relevant service, then retry from inside the container.
- `curl localhost:8000` fails from the host -> sandbox/network reachability differs -> execute the request through `docker compose exec -T backend`.
- Vite reports `Node.js version` or `ERR_INVALID_ARG_VALUE` under Node 21 -> use the bundled Node 24 runtime.
- Vite behavior passes but the user reported Docker-local failure -> test the Docker-exposed application before claiming success.

## Verification checklist

- [ ] Changed Docker service was restarted or confirmed to hot-reload.
- [ ] Focused container regression passes.
- [ ] Representative running API/route result matches the reported scenario.
- [ ] Frontend build uses a supported Node version.
- [ ] Any browser-only limitation is explicitly stated.
