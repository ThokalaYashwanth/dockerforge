# DockerForge — Video Submission Script (2–3 min)

Use a screen recorder (OBS, Loom, QuickTime) at 1080p.
Have the tool already running at http://localhost:3000 before you hit record.

---

## [0:00 – 0:20] INTRO  (talk over the UI)

> "Hi — this is DockerForge, an AI-powered Dockerfile generator
>  I built for the DevSecOps technical assignment.
>  It takes any public GitHub repository URL, analyses the codebase with Claude,
>  generates a Dockerfile, then builds and verifies it live — retrying automatically
>  if the build fails."

*[Pan camera / cursor across the clean dark UI — show the URL input box and step bar]*

---

## [0:20 – 0:45] INPUT THE TEST REPO

> "I'll use a medium-complexity repo — the official FastAPI framework."

*[Type or paste into the URL bar:]*
```
https://github.com/tiangolo/fastapi
```

> "Hit Forge."

*[Click the FORGE button — the step bar animates to Step 1]*

---

## [0:45 – 1:20] WATCH IT WORK — LIVE NARRATION

*[Keep the terminal log visible — narrate what you see scrolling past]*

> "Step 1 — it's cloning the repo with a shallow clone for speed."

*[Step 2 lights up]*

> "Step 2 — scanning the file tree. It picks up `requirements.txt`,
>  `pyproject.toml`, and `setup.py`, so it knows this is a Python project."

*[Step 3 lights up]*

> "Step 3 — it's calling Claude with the file structure and the contents
>  of the key files. Claude is now generating the Dockerfile."

*[Dockerfile appears in the viewer below the terminal]*

> "And here's the generated Dockerfile — a Python slim base image,
>  pip install, uvicorn as the server. Looks correct already."

---

## [1:20 – 1:50] BUILD AND VERIFY

*[Step 4 lights up — build output scrolls]*

> "Step 4 — running docker build. You can see the real build output
>  streaming in. Layer by layer — base image pull, pip install, COPY."

*[If build succeeds first try]*
> "Build succeeded on the first attempt. No retry needed."

*[If a retry happens — great, show it!]*
> "The first build failed — you can see the error in red.
>  DockerForge is sending the error back to Claude for a fix.
>  Attempt 2 — let's see if the revised Dockerfile works…
>  And it does. Build successful."

*[Step 6 lights up]*
> "Step 6 — it spins up the container and checks that it actually starts.
>  Container status: running. Healthy."

---

## [1:50 – 2:20] SHOW THE FINAL DOCKERFILE

*[Scroll down to the Dockerfile viewer — it's now visible with syntax colouring]*

> "Here's the final working Dockerfile, ready to copy.
>  FROM python:3.12-slim, the correct WORKDIR, dependency install,
>  application copy, and CMD using uvicorn on port 8000."

*[Click the COPY button]*
> "One click to copy it to clipboard."

---

## [2:20 – 2:45] WRAP UP — show docker-compose.yml in editor or terminal

*[Quick switch to VS Code or terminal to show project files]*

> "The DockerForge tool itself is fully Dockerized —
>  docker compose up --build and it's running.
>  The backend is FastAPI, the frontend is React served by Nginx,
>  and the Docker socket is bind-mounted so the agent can build
>  target images on the host daemon."

*[Flip back to the UI]*

> "The README covers the full architecture, setup instructions,
>  why I chose Claude, and known edge cases.
>  Thanks for watching!"

---

## Recording Tips

- Keep the terminal log and Dockerfile viewer both visible at once.
- If the build takes > 60 s, speed up that section 2× in post.
- If it fails on all 3 attempts for the demo repo, switch to
  `https://github.com/pallets/flask` — simpler Python, very reliable.
- Total target: **2:30 – 2:45** after light editing.
