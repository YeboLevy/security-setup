"""
secure_config.py — Safe Environment Variable Management
========================================================
This script demonstrates how to correctly load and validate secrets
from a .env file using python-dotenv.

Key principle: Your code should NEVER print, log, or expose actual secret
values. We only show that a variable is "loaded" or "missing".
"""

import os
import sys
from pathlib import Path

# python-dotenv lets us load a .env file into os.environ at runtime.
# WHY: os.environ is the standard Python way to read environment variables.
# Without dotenv, you'd have to set variables manually in your shell every
# time. dotenv automates that for local development.
from dotenv import load_dotenv


# =============================================================================
# STEP 1: Load the .env file
# =============================================================================

def load_environment():
    """
    Load variables from .env into os.environ.

    WHY we look for .env relative to THIS file:
      If you run this script from a different directory, a bare "load_dotenv()"
      might not find the .env file. Using the script's own location makes it
      reliable no matter where you run it from.
    """
    # Find the directory this script lives in
    script_dir = Path(__file__).parent

    # Build the path to .env in the same directory
    env_path = script_dir / ".env"

    if not env_path.exists():
        print("ERROR: .env file not found!")
        print(f"       Expected it at: {env_path}")
        print("       Copy .env.example to .env and fill in your values.")
        sys.exit(1)  # Stop — there's no point continuing without secrets

    # Load the .env file.
    # override=False means: if a variable is ALREADY set in the real environment
    # (e.g., on a production server), don't overwrite it with the .env value.
    # WHY: Production systems set secrets via real env vars, not .env files.
    # The .env file is for LOCAL development only.
    load_dotenv(dotenv_path=env_path, override=False)

    print(f"Loaded environment from: {env_path}\n")


# =============================================================================
# STEP 2: Define which variables are required vs optional
# =============================================================================

# WHY define these explicitly?
# Failing EARLY with a clear message is much better than failing LATER
# with a cryptic error like "NoneType has no attribute 'split'" because
# os.getenv() returned None silently.

REQUIRED_VARS = [
    "DATABASE_URL",
    "SECRET_KEY",
    "OPENAI_API_KEY",
    "STRIPE_SECRET_KEY",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
]

OPTIONAL_VARS = [
    "STRIPE_PUBLISHABLE_KEY",
    "SENDGRID_API_KEY",
    "AWS_REGION",
    "AWS_S3_BUCKET",
    "APP_ENV",
    "DEBUG",
    "LOG_LEVEL",
    "PORT",
    "ALLOWED_HOSTS",
]


# =============================================================================
# STEP 3: Masking — the core security pattern
# =============================================================================

def mask_value(value: str, var_name: str) -> str:
    """
    Returns a SAFE representation of a secret — never the real value.

    WHY mask instead of just saying "loaded"?
      Showing a few characters helps you debug (e.g., verify you loaded the
      right key) without exposing enough for an attacker to use it.
      This is the same pattern used by CI/CD systems like GitHub Actions.

    Examples:
      "sk-proj-abc123xyz"  →  "sk-p***xyz  (17 chars)"
      "postgresql://..."   →  "post***..."  (35 chars)"
    """
    if not value:
        return "[empty string — this might be a problem!]"

    length = len(value)

    # For very short values, just show the length
    if length <= 6:
        return f"{'*' * length}  ({length} chars)"

    # For longer values, show first 4 and last 3 characters
    # This is enough to identify WHICH key is loaded without revealing it
    visible_start = value[:4]
    visible_end = value[-3:]
    hidden_count = length - 7
    return f"{visible_start}{'*' * min(hidden_count, 8)}{visible_end}  ({length} chars)"


def is_non_secret(var_name: str) -> bool:
    """
    Some variables aren't secrets — it's safe to show them in full.
    WHY: Hiding "DEBUG=true" is security theater. Real secrets are keys/passwords.
    """
    non_secrets = {"APP_ENV", "DEBUG", "LOG_LEVEL", "PORT", "ALLOWED_HOSTS", "AWS_REGION", "AWS_S3_BUCKET"}
    return var_name in non_secrets


# =============================================================================
# STEP 4: Check and report on all variables
# =============================================================================

def check_variables():
    """
    Validate all required variables and report status — safely.
    Returns True if all required vars are present, False otherwise.
    """
    missing = []
    print("=" * 60)
    print("REQUIRED VARIABLES")
    print("=" * 60)

    for var in REQUIRED_VARS:
        value = os.getenv(var)  # Returns None if not set

        if value is None:
            # Missing — this is a problem we need to report
            print(f"  MISSING  {var}")
            missing.append(var)
        else:
            # Present — show masked value, never the real one
            if is_non_secret(var):
                display = value
            else:
                display = mask_value(value, var)
            print(f"  LOADED   {var} = {display}")

    print()
    print("=" * 60)
    print("OPTIONAL VARIABLES")
    print("=" * 60)

    for var in OPTIONAL_VARS:
        value = os.getenv(var)

        if value is None:
            print(f"  not set  {var}  (optional — using default)")
        else:
            if is_non_secret(var):
                display = value
            else:
                display = mask_value(value, var)
            print(f"  LOADED   {var} = {display}")

    print()

    # Report the result clearly
    if missing:
        print("=" * 60)
        print("WARNINGS")
        print("=" * 60)
        print(f"  {len(missing)} required variable(s) are missing:")
        for var in missing:
            print(f"    - {var}")
        print()
        print("  To fix: open your .env file and add the missing variables.")
        print("  See .env.example for the expected format.")
        return False

    print("All required variables are loaded correctly.")
    return True


# =============================================================================
# STEP 5: Demonstrate safe config access patterns
# =============================================================================

def demonstrate_safe_access():
    """
    Show the RIGHT and WRONG ways to use environment variables in your app.
    This is purely educational — not something you'd include in real code.
    """
    print()
    print("=" * 60)
    print("DEMO: Safe vs Unsafe Config Access Patterns")
    print("=" * 60)

    # --- WRONG patterns ---
    print()
    print("WRONG — Do NOT do these:")
    print()
    # (We print the pattern as a string, not actually doing the bad thing)
    print('  # Bad: Hardcoded secret')
    print('  api_key = "sk-abc123realkey"')
    print()
    print('  # Bad: Printing the actual value in logs')
    print('  print(f"Using API key: {os.getenv(\'API_KEY\')}")')
    print()
    print('  # Bad: No default, silently returns None — crashes later')
    print('  db_url = os.getenv("DATABASE_URL")  # Could be None!')
    print()

    # --- RIGHT patterns ---
    print("RIGHT — Do these instead:")
    print()
    print('  # Good: Read from environment, fail fast if missing')
    print('  api_key = os.environ["OPENAI_API_KEY"]  # Raises KeyError if missing')
    print()
    print('  # Good: Log that a key is loaded, never the value')
    print('  print(f"API key loaded: {\'yes\' if api_key else \'NO — CHECK YOUR .env\'}")')
    print()
    print('  # Good: Provide safe defaults only for non-secrets')
    print('  port = int(os.getenv("PORT", "8000"))  # Safe — port is not a secret')
    print('  debug = os.getenv("DEBUG", "false").lower() == "true"')
    print()

    # Demonstrate safe usage with our loaded vars
    port = int(os.getenv("PORT", "8000"))
    debug = os.getenv("DEBUG", "false").lower() == "true"
    app_env = os.getenv("APP_ENV", "unknown")

    print("Current safe (non-secret) config values:")
    print(f"  PORT    = {port}")
    print(f"  DEBUG   = {debug}")
    print(f"  APP_ENV = {app_env}")


# =============================================================================
# STEP 6: Security audit helper
# =============================================================================

def security_audit():
    """
    Quick security self-check: are we running with appropriate settings?
    WHY: Catching misconfigurations in dev saves you from production disasters.
    """
    print()
    print("=" * 60)
    print("SECURITY AUDIT")
    print("=" * 60)

    warnings_found = False
    app_env = os.getenv("APP_ENV", "development")
    debug = os.getenv("DEBUG", "false").lower() == "true"
    secret_key = os.getenv("SECRET_KEY", "")

    # Check 1: Debug mode in production
    if debug and app_env == "production":
        print("  [!] WARNING: DEBUG=true in production — this exposes stack traces!")
        warnings_found = True
    else:
        print(f"  [OK] Debug mode: {debug} (env: {app_env})")

    # Check 2: Secret key strength
    if len(secret_key) < 32:
        print(f"  [!] WARNING: SECRET_KEY is too short ({len(secret_key)} chars). Use 32+ random chars.")
        warnings_found = True
    else:
        print(f"  [OK] SECRET_KEY length: {len(secret_key)} chars (good — 32+ required)")

    # Check 3: Weak/placeholder secret keys
    weak_patterns = ["your-key-here", "changeme", "secret", "password", "generate-a-strong"]
    if any(pattern in secret_key.lower() for pattern in weak_patterns):
        print("  [!] WARNING: SECRET_KEY looks like a placeholder. Replace it with a real random value!")
        warnings_found = True

    # Check 4: AWS keys format (real AWS keys start with AKIA)
    aws_key = os.getenv("AWS_ACCESS_KEY_ID", "")
    if aws_key and not aws_key.startswith("AKIA"):
        print("  [!] NOTE: AWS_ACCESS_KEY_ID doesn't match expected format (should start with AKIA)")

    if not warnings_found:
        print("  No security issues detected for current environment.")

    print()


# =============================================================================
# Main entry point
# =============================================================================

if __name__ == "__main__":
    print()
    print("Secure Config Loader — Environment Variable Checker")
    print("(Secrets are masked — actual values are never displayed)")
    print()

    # Step 1: Load the .env file
    load_environment()

    # Step 2: Check all variables
    all_present = check_variables()

    # Step 3: Show safe access patterns
    demonstrate_safe_access()

    # Step 4: Run security audit
    security_audit()

    # Exit with error code if required vars are missing
    # WHY: Scripts/CI pipelines check exit codes. Exit 1 = failure,
    # so your deploy pipeline can catch a broken config before it goes live.
    if not all_present:
        sys.exit(1)
