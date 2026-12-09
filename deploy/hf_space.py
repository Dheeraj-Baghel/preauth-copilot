"""Deploy the backend to a Hugging Face Space.

    cd backend && uv run --with huggingface_hub python ../deploy/hf_space.py [--private]

Reads HF_TOKEN, DATABASE_URL_DEPLOY, GEMINI_API_KEY and AUTH_JWT_SECRET from the repository's
.env file. Secrets are sent to the Space's secret store; they are never printed and never
uploaded as files. If AUTH_JWT_SECRET is missing or too short, one is generated and written
back to .env so that a later deploy does not sign everyone out.
"""

import secrets
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
SPACE_NAME = "preauth-copilot-api"
BUNDLE = ["backend", "data/reference", "evals/fixtures/model_answers"]
SKIP = shutil.ignore_patterns(".venv", "__pycache__", "var", "*.pyc", ".pytest_cache", ".ruff_cache", "tests")


def read_env(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main() -> None:
    env_path = ROOT / ".env"
    env = read_env(env_path)
    missing = [k for k in ("HF_TOKEN", "DATABASE_URL_DEPLOY", "GEMINI_API_KEY") if not env.get(k)]
    if missing:
        raise SystemExit(f"Fill in and save these in .env first: {', '.join(missing)}")
    if len(env.get("AUTH_JWT_SECRET", "")) < 32:
        env["AUTH_JWT_SECRET"] = secrets.token_urlsafe(48)
        lines = env_path.read_text(encoding="utf-8").splitlines()
        lines = [line for line in lines if not line.startswith("AUTH_JWT_SECRET=")]
        lines.append(f"AUTH_JWT_SECRET={env['AUTH_JWT_SECRET']}")
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("Generated a signing secret and saved it in .env")

    api = HfApi(token=env["HF_TOKEN"])
    user = api.whoami()["name"]
    repo_id = f"{user}/{SPACE_NAME}"
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", private="--private" in sys.argv, exist_ok=True)
    for name, value in (
        ("DATABASE_URL", env["DATABASE_URL_DEPLOY"]),
        ("AUTH_JWT_SECRET", env["AUTH_JWT_SECRET"]),
        ("GEMINI_API_KEY", env["GEMINI_API_KEY"]),
    ):
        api.add_space_secret(repo_id, name, value)

    with TemporaryDirectory() as folder:
        bundle = Path(folder)
        for part in BUNDLE:
            shutil.copytree(ROOT / part, bundle / part, ignore=SKIP)
        shutil.copy(ROOT / "deploy" / "Dockerfile", bundle / "Dockerfile")
        shutil.copy(ROOT / "deploy" / "start.sh", bundle / "start.sh")
        shutil.copy(ROOT / "deploy" / "SPACE_README.md", bundle / "README.md")
        api.upload_folder(
            repo_id=repo_id,
            repo_type="space",
            folder_path=bundle,
            commit_message="Deploy backend",
            delete_patterns=["*"],  # the Space mirrors the bundle exactly
        )
    print(f"Uploaded. The Space builds and starts at https://huggingface.co/spaces/{repo_id}")
    print(f"API address for the web app: https://{user.lower()}-{SPACE_NAME}.hf.space")


if __name__ == "__main__":
    main()
