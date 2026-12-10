"""Generate the Pages commit from committed course materials. Prints the commit SHA."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess


ROOT = Path(__file__).resolve().parents[3]
COURSE = "DSC5001_2026A"
REVIEW = f"{COURSE}/SDSC5001_中英对照复习讲解.html"


def build():
    with TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        env = {**os.environ, "GIT_INDEX_FILE": str(scratch / "index")}

        def git(*args):
            return subprocess.check_output(["git", "-C", str(ROOT), *args], env=env).decode().strip()

        def stage(path, blob):
            git("update-index", "--add", "--cacheinfo", "100644", blob, path)

        git("read-tree", f"main:{COURSE}/Resources")
        git("read-tree", "--prefix=assets/slides/", f"main:{COURSE}/Lecture")
        for path in ("index.html", "slides.html", "viewer.js"):
            contents = git("show", f"main:{COURSE}/Resources/{path}")
            file = scratch / path
            file.write_text(contents.replace("../Lecture/", "./assets/slides/") + "\n", encoding="utf-8")
            stage(path, git("hash-object", "-w", str(file)))

        review = git("rev-parse", f"main:{REVIEW}")
        stage(REVIEW, review)
        stage("study/quick-review.html", review)
        empty = scratch / "empty"
        empty.touch()
        stage(".nojekyll", git("hash-object", "-w", str(empty)))

        tree = git("write-tree")
        parent = git("rev-parse", "--verify", "website")
        print(git("commit-tree", tree, "-p", parent, "-m", "Publish SDSC5001 website and standalone review"))


if __name__ == "__main__":
    build()
