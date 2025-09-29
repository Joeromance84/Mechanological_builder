# src/mb/packager.py
import json, hashlib, zipfile
from pathlib import Path
from typing import Optional

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

def build_bundle(src_dir: str, out_dir: str = "apps", bundle_name: Optional[str] = None) -> str:
    src = Path(src_dir)
    manifest = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
    name = manifest["name"]
    version = manifest.get("version", "0.1.0")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bundle = bundle_name or f"{name}-{version}.zip"
    bundle_path = out / bundle

    # integrity map of files
    app_dir = src / "app"
    app_hashes = {}
    for p in app_dir.rglob("*"):
        if p.is_file():
            rel = p.relative_to(src).as_posix()
            app_hashes[rel] = sha256_file(p)

    manifest["integrity"] = {"algo": "sha256", "files": app_hashes}
    temp_manifest = src / "_manifest.with_integrity.json"
    temp_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        # include app dir
        for p in app_dir.rglob("*"):
            if p.is_file():
                z.write(p, arcname=p.relative_to(src).as_posix())
        # include manifest (with integrity)
        z.write(temp_manifest, arcname="manifest.json")
        # include common extras
        for extra in ("requirements.txt", "README.md", "assets"):
            ep = src / extra
            if ep.exists():
                if ep.is_file():
                    z.write(ep, arcname=ep.name)
                else:
                    for p in ep.rglob("*"):
                        if p.is_file():
                            z.write(p, arcname=p.relative_to(src).as_posix())

    temp_manifest.unlink(missing_ok=True)
    return str(bundle_path)
