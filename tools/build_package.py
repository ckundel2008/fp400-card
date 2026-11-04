"""Build an integration-only beta. Never copy files into a controller app."""
from pathlib import Path
from hashlib import sha256
import json
import zipfile

from build_frontend import build as build_frontend

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def build():
    build_frontend()
    if (ROOT / "repository.yaml").exists() or (ROOT / "fp400_setup").exists():
        raise ValueError("Keep the HA app in its separate controller repository")
    DIST.mkdir(exist_ok=True)
    target = DIST / "FP400-Integration-Beta.zip"
    sources = [ROOT / "custom_components", ROOT / "docs"]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for source in sources:
            for item in sorted(source.rglob("*")):
                if item.is_symlink():
                    raise ValueError("Symlink in release")
                if item.is_file() and "__pycache__" not in item.parts and "history" not in item.parts and item.suffix != ".pyc":
                    archive.write(item, item.relative_to(ROOT).as_posix())
        for name in ("README.md", "ANLEITUNG.md", "LICENSE", "THIRD-PARTY.md", "PRUEFSTAND.md"):
            archive.write(ROOT / name, name)
    manifest = {target.name: sha256(target.read_bytes()).hexdigest()}
    (DIST / "SHA256SUMS.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"package": str(target), "sha256": manifest[target.name]}, indent=2))
    return target


if __name__ == "__main__":
    build()
