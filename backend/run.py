"""Launch the local demo with temporary random credentials and no public binding."""
import os
import secrets


def main():
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit("Optional approved HTTP packages required; use python -m backend.demo for offline CLI.") from exc
    from .storage import ROLES
    for actor in ROLES:
        key = "TRUSTLENS_TOKEN_" + actor.upper()
        if not os.environ.get(key):
            os.environ[key] = secrets.token_urlsafe(24)
        print(actor + " demo token: " + os.environ[key])
    print("Local synthetic workspace: http://127.0.0.1:8000/")
    print("Do not share tokens or use real customer data.")
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
