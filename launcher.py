"""One-command launcher: prepares .env, runs tests, checks Gemini, starts API and UI."""
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).parent
API_PORT, UI_PORT = 8000, 8501


def ensure_env() -> bool:
    """Create .env on first run and ask for the API key if it is empty. Returns offline flag."""
    env = ROOT / ".env"
    if not env.exists():
        shutil.copy(ROOT / ".env.example", env)
    text = env.read_text(encoding="utf-8")
    if re.search(r"^GOOGLE_API_KEY=[ \t]*\S+", text, re.MULTILINE) or "OFFLINE_MODE=true" in text:
        return False
    print("\nNo Gemini API key found. Get a free one at https://aistudio.google.com")
    key = input("Paste your key here (or press Enter to run in offline demo mode): ")
    key = key.strip().strip('"').strip("'")
    if not key:
        return True
    text = re.sub(r"^GOOGLE_API_KEY=.*$", f"GOOGLE_API_KEY={key}", text, flags=re.MULTILINE)
    env.write_text(text, encoding="utf-8")
    print("Saved to .env (kept local, never uploaded).")
    return False


def run_tests() -> None:
    print("\n[1/3] Running automated tests...")
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:warnings"],
                            cwd=ROOT, capture_output=True, text=True, check=False)
    lines = result.stdout.strip().splitlines()
    print("      " + (lines[-1] if lines else "no output"))
    if result.returncode != 0:
        print("      WARNING: some tests failed. Details:\n" + result.stdout[-1500:])


def check_gemini() -> None:
    print("[2/3] Checking Gemini connection...")
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        from critiguard.config import get_settings

        s = get_settings()
        if s.google_api_key is None:
            print("      skipped (no key)")
            return
        ChatGoogleGenerativeAI(
            model=s.gemini_model, api_key=s.google_api_key.get_secret_value(),
            timeout=30, max_retries=0).invoke("Say OK")
        print(f"      OK: model {s.gemini_model} works")
    except Exception as exc:  # noqa: BLE001 - diagnostic only, never blocks startup
        msg = str(exc)
        hint = ("model not available: set GEMINI_MODEL in .env to a model listed in AI Studio"
                if "404" in msg else "Gemini is busy (503): the app retries automatically"
                if "503" in msg else "key rejected: check GOOGLE_API_KEY in .env"
                if "API key" in msg or "403" in msg or "400" in msg else msg[:200])
        print(f"      PROBLEM: {hint}")


def wait_for(url: str, seconds: int = 40) -> bool:
    for _ in range(seconds):
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except OSError:
            time.sleep(1)
    return False


def main() -> None:
    no_browser = "--no-browser" in sys.argv
    offline = ensure_env()
    run_tests()
    child_env = {**os.environ, "CRITIGUARD_API": f"http://localhost:{API_PORT}"}
    if offline:
        child_env["OFFLINE_MODE"] = "true"
        print("[2/3] Offline demo mode: Gemini is skipped, rule-based answers only.")
    else:
        check_gemini()
    print("[3/3] Starting CritiGuard AI...")
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "critiguard.api:app", "--port", str(API_PORT)],
        cwd=ROOT, env=child_env)
    ui = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "ui/app.py", "--server.headless", "true",
         "--server.port", str(UI_PORT), "--browser.gatherUsageStats", "false"],
        cwd=ROOT, env=child_env)
    try:
        if not wait_for(f"http://localhost:{API_PORT}/healthz"):
            print("The API did not start. See the messages above.")
            return
        url = f"http://localhost:{UI_PORT}"
        print(f"\nReady. Open {url}  (API docs: http://localhost:{API_PORT}/docs)")
        print("Press Ctrl+C in this window to stop.")
        if not no_browser:
            wait_for(url, 20)
            webbrowser.open(url)
        while api.poll() is None and ui.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        for proc in (api, ui):
            proc.terminate()


if __name__ == "__main__":
    main()
