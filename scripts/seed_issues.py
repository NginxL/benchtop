"""Create the starter issues from docs/issues.json on your GitHub repo.

    gh auth login                  # once
    python scripts/seed_issues.py  # run from the repo folder

Skips any issue whose title already exists, so running it twice is safe.
"""
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLORS = {"good first issue": "4fe0a6", "help wanted": "00aeef", "silence": "5fd2ff", "vfx": "a970ff",
          "deliverables": "ffb547", "doctor": "ff5c7a", "hub": "8a93a3", "packaging": "c9a27a", "fillers": "ffd23f",
          "timecode": "29d3ff", "windows": "3d8bff", "docs": "b6e34a", "i18n": "ff6fb5", "tool idea": "8c6cff"}


def main():
    issues = json.load(open(os.path.join(ROOT, "docs", "issues.json")))
    out = subprocess.run(["gh", "issue", "list", "--state", "all", "--limit", "500", "--json", "title"],
                         capture_output=True, text=True, check=True).stdout
    existing = {i["title"] for i in json.loads(out or "[]")}
    for label, color in COLORS.items():
        subprocess.run(["gh", "label", "create", label, "--color", color, "--force"], capture_output=True)
    for it in issues:
        if it["title"] in existing:
            print("skip  ", it["title"])
            continue
        cmd = ["gh", "issue", "create", "--title", it["title"], "--body", it["body"]]
        for lab in it["labels"]:
            cmd += ["--label", lab]
        subprocess.run(cmd, check=True)
        print("made  ", it["title"])


if __name__ == "__main__":
    main()
