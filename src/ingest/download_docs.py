import subprocess
from src.config import RAW_DIR, REPO_OWNER, REPO_NAME

REPO_DIR = RAW_DIR / "fastapi_repo"


def run(cmd, cwd=None):
    subprocess.run(cmd, cwd=cwd, check=True)


def main():
    if REPO_DIR.exists():
        print(f"Already downloaded: {REPO_DIR}")
        return
    url = f"https://github.com/{REPO_OWNER}/{REPO_NAME}.git"
    # --depth 1: latest commit only. --sparse: only fetch the folders we ask for.
    run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", url, str(REPO_DIR)])
    # docs/en/docs = English docs, docs_src = code examples the docs include
    run(["git", "sparse-checkout", "set", "docs/en/docs", "docs_src"], cwd=REPO_DIR)
    print("Docs downloaded.")


if __name__ == "__main__":
    main()