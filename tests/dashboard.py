"""Offline dashboard check. Run python -m tests.dashboard /path/to/chromium."""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from bic import analyze
from bic.models import REFERENCE_NOW, Thread, asset_path


def deal(name, sent_at):
    thread = Thread.from_dict({"brand": name, "messages": [
        {"from_role": "brand", "sent_at": sent_at, "body": "I'll send the contract tomorrow."},
    ]})
    return {"thread": thread.to_dict(), "answer": analyze(thread)}


def main():
    deals = [
        deal("East", "2026-12-01T00:30:00+09:00"),
        deal("West", "2026-12-05T23:50:00-08:00"),
    ]
    data = json.dumps({"now": REFERENCE_NOW, "deals": deals})
    mock = f"<script>window.fetch = async () => ({{ok: true, json: async () => ({data})}});</script>"
    checks = """
    <script>
    window.addEventListener("load", () => {
      const datesMatch = (day, iso) =>
        document.querySelector(".message time").textContent === day &&
        document.querySelector("#events a").textContent.startsWith(day + " ·") &&
        document.querySelector("#items .meta").textContent.startsWith(day + " ·") &&
        get("nudge").value.includes(iso);
      const east = datesMatch("Dec 1", "2026-12-01");
      get("deals").children[1].click();
      const west = datesMatch("Dec 5", "2026-12-05");
      document.body.textContent = east && west ? "PASS sender dates" : "FAIL sender dates";
    });
    </script>
    """
    html = asset_path("ui/index.html").read_text(encoding="utf-8")
    html = html.replace("<script>", mock + "<script>", 1).replace("</body>", checks + "</body>")
    with TemporaryDirectory() as directory:
        page = Path(directory) / "dashboard.html"
        page.write_text(html, encoding="utf-8")
        result = subprocess.run([
            *sys.argv[1:], "--headless", "--disable-background-networking", "--no-proxy-server",
            "--host-resolver-rules=MAP * ~NOTFOUND", "--virtual-time-budget=2000", "--dump-dom", page.as_uri(),
        ], capture_output=True, text=True, check=True, timeout=30)
    passed = "<body>PASS sender dates</body>" in result.stdout
    print("PASS sender dates" if passed else "FAIL sender dates")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
