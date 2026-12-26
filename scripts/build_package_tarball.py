"""Build a reproducible package tarball from an unpacked package directory.

    python3 scripts/build_package_tarball.py <package-dir> <output.tar.gz>

The index pins each version by the SHA-256 of its tarball, so the bytes have to be
reproducible: entries are sorted by name, every entry gets the same fixed mtime,
mode 0644, uid/gid 0 and no owner names, the archive uses plain USTAR with no pax
headers, and the gzip header carries mtime 0. The mtime is a constant rather than
`SOURCE_DATE_EPOCH`, because an ambient value in the build environment would
silently change every digest. Rebuilding the same directory reproduces the digest.
"""

import gzip
import hashlib
import io
import sys
import tarfile
from pathlib import Path

FIXED_MTIME = 0  # 1970-01-01T00:00:00Z, a constant so digests never depend on the environment


def build(package_dir: Path, output: Path) -> str:
    files = sorted(path for path in package_dir.rglob("*") if path.is_file())
    if not files:
        raise SystemExit(f"Error: {package_dir} contains no files")

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for path in files:
            data = path.read_bytes()
            info = tarfile.TarInfo(path.relative_to(package_dir).as_posix())
            info.size = len(data)
            info.mtime = FIXED_MTIME
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.type = tarfile.REGTYPE
            archive.addfile(info, io.BytesIO(data))

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0, compresslevel=9) as compressed:
            compressed.write(buffer.getvalue())

    return hashlib.sha256(output.read_bytes()).hexdigest()


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("Usage: python3 scripts/build_package_tarball.py <package-dir> <output.tar.gz>", file=sys.stderr)
        return 2
    package_dir, output = Path(argv[1]), Path(argv[2])
    digest = build(package_dir, output)
    print(f"Built {output} ({output.stat().st_size} bytes)")
    print(f"sha256-{digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
