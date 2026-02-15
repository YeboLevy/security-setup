# Secrets Management & Security Best Practices

A practical guide for keeping credentials out of your code.

---

## Table of Contents
1. [Why This Matters](#why-this-matters)
2. [The .env Pattern](#the-env-pattern)
3. [The Golden Rules](#the-golden-rules)
4. [Oh No — I Committed a Secret!](#oh-no--i-committed-a-secret)
5. [Beyond .env: Production Secrets](#beyond-env-production-secrets)
6. [Pre-commit Hooks: Automated Protection](#pre-commit-hooks-automated-protection)
7. [Quick Reference Checklist](#quick-reference-checklist)

---

## Why This Matters

Leaked credentials are one of the most common causes of security breaches. They happen because developers make honest mistakes — copy-pasting a key to test something, committing a file they thought was ignored, pushing "just this once."

**Real consequences of leaked secrets:**
- Cryptocurrency miners run up massive AWS bills (thousands of dollars overnight)
- Customer data is stolen and sold
- Attackers use your API keys to send spam from your accounts
- Your accounts get banned by API providers
- Companies face regulatory fines under GDPR, HIPAA, etc.

**GitHub actively scans for secrets.** When you push, GitHub checks for known key formats (AWS, Stripe, OpenAI, etc.) and alerts you — or alerts the API provider who then revokes the key. This is good, but the damage window can still be minutes.

---

## The .env Pattern

### How it works

```
Your project/
├── .env.example    ← COMMIT THIS  (template, no real values)
├── .env            ← NEVER COMMIT (your real secrets)
├── .gitignore      ← COMMIT THIS  (tells git to ignore .env)
└── your_code.py    ← COMMIT THIS  (reads secrets from env, not hardcoded)
```

### The three-file system

| File | Committed to Git? | Purpose |
|------|:-----------------:|---------|
| `.env.example` | YES | Documents which variables are needed (safe template) |
| `.env` | **NO** | Your actual secrets (local only) |
| `.gitignore` | YES | Prevents `.env` from being committed |

### In your Python code

```python
import os
from dotenv import load_dotenv

load_dotenv()  # Reads .env into os.environ

# Access variables — fails loudly if missing (good!)
api_key = os.environ["OPENAI_API_KEY"]

# With a safe default for non-secrets
port = int(os.getenv("PORT", "8000"))
```

---

## The Golden Rules

### Rule 1: Never hardcode secrets in code

```python
# WRONG — this goes into git history forever
api_key = "sk-abc123"
password = "hunter2"

# RIGHT — read from environment
api_key = os.environ["API_KEY"]
password = os.environ["DB_PASSWORD"]
```

### Rule 2: Never log or print secret values

```python
# WRONG — secrets end up in log files, which may be stored insecurely
print(f"Connecting with key: {api_key}")
logging.info(f"API key: {os.getenv('API_KEY')}")

# RIGHT — log that you have a key, not what it is
print(f"API key loaded: {'yes' if api_key else 'MISSING'}")
logging.info("API key: [configured]")
```

### Rule 3: .env is for local development only

On real servers (production, staging), set environment variables through:
- Your hosting platform's dashboard (Heroku, Railway, Fly.io)
- A secrets manager (AWS Secrets Manager, HashiCorp Vault)
- Kubernetes Secrets
- CI/CD environment variable settings (GitHub Actions, etc.)

The `.env` file should **not exist** on production servers.

### Rule 4: Use different keys per environment

| Environment | Key type |
|-------------|----------|
| Local dev | Test/sandbox keys |
| Staging | Separate test keys |
| Production | Live keys (tightest access) |

If your dev key leaks, your production data is still safe.

### Rule 5: Principle of Least Privilege

Give your app only the permissions it actually needs:
- An app that only reads from S3 should have read-only S3 credentials
- An app that only sends emails shouldn't have database credentials
- Separate API keys for separate services

---

## Oh No — I Committed a Secret!

**IMPORTANT:** Removing a file from git does NOT remove it from history.
If you committed a secret, it is in your git history forever unless you take action.

### Immediate steps (do these NOW, order matters)

#### Step 1: Revoke the secret immediately
Before anything else — go to the service that issued the key and invalidate it.
A revoked key can't be used even if someone finds it in your git history.

- AWS: IAM → Users → Security credentials → Delete access key
- OpenAI: platform.openai.com → API keys → Revoke
- Stripe: dashboard.stripe.com → Developers → API keys → Roll key
- GitHub: Settings → Developer settings → Personal access tokens → Delete

#### Step 2: Generate a new key
After revoking, generate a fresh replacement key.

#### Step 3: Remove the secret from git history

**If you haven't pushed yet** (fastest fix):
```bash
# Undo the last commit, keeping your file changes
git reset HEAD~1

# Now add .env to .gitignore if it isn't already, then
git add .gitignore
git commit -m "Add .env to gitignore"

# The secret commit is gone from local history
```

**If you already pushed** (more involved):

Option A — Use git-filter-repo (recommended):
```bash
# Install
pip install git-filter-repo

# Remove the file from ALL history
git filter-repo --path .env --invert-paths

# Force-push to overwrite remote history
# WARNING: This rewrites history — coordinate with your team first!
git push origin --force --all
```

Option B — Treat the repo as compromised:
If the repo is public and the secret was exposed for any time, assume it was
scraped by automated bots (they watch GitHub in real time). Don't try to
"clean" it — the key is already compromised. Just revoke and rotate.

#### Step 4: Check if it was exposed

```bash
# Search your entire git history for the secret
git log --all --full-history -- .env
git grep "sk-your-key" $(git rev-list --all)
```

#### Step 5: Audit for unauthorized use

- Check AWS CloudTrail for unexpected API calls
- Check Stripe for unexpected charges or API activity
- Check OpenAI usage dashboard for unusual activity

---

## Beyond .env: Production Secrets

For anything beyond local development, use a dedicated secrets manager.

### AWS Secrets Manager
```python
import boto3
import json

def get_secret(secret_name):
    client = boto3.client("secretsmanager", region_name="us-east-1")
    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response["SecretString"])

secrets = get_secret("myapp/production/database")
db_password = secrets["password"]
```

### Environment variables in cloud platforms

Most platforms have a first-class UI for this:
- **Heroku:** `heroku config:set API_KEY=value`
- **Railway:** Dashboard → Variables
- **Fly.io:** `fly secrets set API_KEY=value`
- **GitHub Actions:** Repository Settings → Secrets and variables

### HashiCorp Vault

For larger teams, Vault provides centralized secret storage with access controls,
audit logging, and automatic secret rotation.

---

## Pre-commit Hooks: Automated Protection

Pre-commit hooks run before every `git commit` and can block commits that
contain secrets. This is your safety net when human vigilance fails.

### Install detect-secrets
```bash
pip install detect-secrets pre-commit
```

### Create .pre-commit-config.yaml
```yaml
repos:
  - repo: https://github.com/Yelp/detect-secrets
    rev: v1.4.0
    hooks:
      - id: detect-secrets
        args: ['--baseline', '.secrets.baseline']
```

### Set it up
```bash
# Create a baseline (scans current codebase)
detect-secrets scan > .secrets.baseline

# Install the hooks
pre-commit install

# Now every commit is scanned — secrets are blocked automatically
```

### What it catches
- AWS access keys
- Private keys (RSA, EC, etc.)
- Basic auth credentials in URLs
- High-entropy strings that look like API keys
- Common patterns from 30+ providers

---

## Quick Reference Checklist

Use this when starting a new project or reviewing an existing one.

### New project setup
- [ ] Create `.gitignore` before your first commit
- [ ] Add `.env` to `.gitignore`
- [ ] Create `.env.example` with placeholder values
- [ ] Install `python-dotenv` and use `load_dotenv()` in your code
- [ ] Verify `.env` shows as "Untracked" in `git status`, NOT "Changes to be committed"
- [ ] Install `detect-secrets` pre-commit hook

### Before every commit
- [ ] Run `git status` — is `.env` listed? If yes, STOP and fix `.gitignore`
- [ ] Run `git diff --staged` — scan for any strings that look like keys
- [ ] Check that no `print()` statements output secret values

### Key verification command
```bash
# This should show .env as ignored — if it doesn't, your .gitignore has a problem
git check-ignore -v .env
```

### Generate a strong SECRET_KEY
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

*Remember: Security is a habit, not a feature. The goal is to make the safe path the easy path.*
