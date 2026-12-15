"""Fail if the benchmark leaks into either Standard ZIP or its runtime skill files."""
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def check(name: str, data: bytes) -> None:
    path = "/" + name.replace("\\", "/").lower()
    if "/benchmarks/" in path or "/evals/" in path or "/skill_ab/" in path:
        raise ValueError(f"Test payload in {name}")
    if b"benchmarks/skill_ab" in data.lower().replace(b"\\", b"/"):
        raise ValueError(f"Reference to the benchmark in {name}")


def main() -> None:
    for f in (ROOT / "skills").rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            check(f.relative_to(ROOT).as_posix(), f.read_bytes())
    for suffix in ("", "-store"):
        archive = ROOT / "dist" / f"MathModel-Skill-Standard{suffix}.zip"
        with ZipFile(archive) as package:
            for info in package.infolist():
                check(info.filename, package.read(info))
            print(archive.name, len(package.infolist()), "entries checked")


if __name__ == "__main__":
    main()
