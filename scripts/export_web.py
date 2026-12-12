"""Build or verify the flat static frontend from one committed Git tree."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import re
import subprocess
import tarfile


ROOT = Path(__file__).resolve().parents[1]
ASSETS = (
    "app.js", "character.html", "character.js", "design.html", "design.js",
    "index.html", "map.html", "map.js", "shared.js", "skill-tree.html", "styles.css",
)


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, stderr=subprocess.PIPE)


def build(revision):
    if revision != "HEAD" and not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Use HEAD or a full commit SHA")
    commit = git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
    paths = ["LICENSE", *("web/" + name for name in ASSETS)]
    blobs = {}
    for entry in git("ls-tree", "-rz", commit, "--", *paths).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            mode, kind, oid = meta.split()
            if mode == b"100644" and kind == b"blob":
                blobs[path] = oid.decode()

    # Keep the version in the gzip header, leaving the original web root layout intact.
    output = io.BytesIO()
    with gzip.GzipFile(filename=f"{commit}.tar", fileobj=output, mode="wb", compresslevel=9, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for path in paths:
                if path.encode() not in blobs:
                    raise ValueError(f"Missing or non-regular file: {path}")
                data = git("cat-file", "blob", blobs[path.encode()])
                member = tarfile.TarInfo(Path(path).name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
    return commit, output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD", help="HEAD or a full commit SHA")
    parser.add_argument("--check", action="store_true", help="compare the archive without writing")
    parser.add_argument("--output", type=Path, help="override the archive path for build or check")
    args = parser.parse_args()
    try:
        commit, data = build(args.revision)
        path = args.output or ROOT / "dist" / f"llm_todo-web-{commit}.tar.gz"
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Refusing a linked archive or output directory")
        if args.check or path.exists():
            if not path.is_file() or path.read_bytes() != data:
                raise ValueError("Archive missing or different from the selected commit")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
    except subprocess.CalledProcessError:
        parser.error("Cannot read the selected commit and assets from Git")
    except OSError:
        parser.error("Cannot access Git or the archive")
    except ValueError as error:
        parser.error(str(error))
    print(f"{commit}  {hashlib.sha256(data).hexdigest()}  {path.name}")


if __name__ == "__main__":
    main()
