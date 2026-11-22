import json
import re
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path("screenshots")
MANIFEST = Path("screenshots.json")
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
THUMB_WIDTH = 960
LARGE_WIDTH = 1920
THUMB_QUALITY = 76
LARGE_QUALITY = 82
GENERATED = ("thumbs", "large")


def natural(name):
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def load_previous():
    try:
        return json.loads(MANIFEST.read_text("utf-8")).get("games", {})
    except Exception:
        return {}


def save_webp(image, destination, width, quality):
    destination.parent.mkdir(parents=True, exist_ok=True)
    out = image
    if image.width > width:
        out = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
    if out.mode not in ("RGB", "RGBA"):
        out = out.convert("RGBA" if "A" in out.mode or "transparency" in out.info else "RGB")
    out.save(destination, "WEBP", quality=quality, method=6)


def build_game(folder, previous):
    known = {entry["file"]: entry for entry in previous}
    files = sorted(
        (f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONS),
        key=lambda f: natural(f.name),
    )
    used = set()
    entries = []
    for file in files:
        unique = file.stem
        counter = 2
        while unique in used:
            unique = f"{file.stem}-{counter}"
            counter += 1
        used.add(unique)
        is_gif = file.suffix.lower() == ".gif"
        thumb = f"thumbs/{unique}.webp"
        large = file.name if is_gif else f"large/{unique}.webp"
        size = file.stat().st_size
        prior = known.get(file.name)
        fresh = (
            prior
            and prior.get("size") == size
            and prior.get("thumb") == thumb
            and prior.get("large") == large
            and (folder / thumb).exists()
            and (is_gif or (folder / large).exists())
        )
        if not fresh:
            try:
                with Image.open(file) as raw:
                    image = ImageOps.exif_transpose(raw)
                    image.load()
                    save_webp(image, folder / thumb, THUMB_WIDTH, THUMB_QUALITY)
                    if not is_gif:
                        save_webp(image, folder / large, LARGE_WIDTH, LARGE_QUALITY)
                print(f"built   {file}")
            except Exception as error:
                print(f"skipped {file}: {error}")
                continue
        entries.append({"file": file.name, "thumb": thumb, "large": large, "size": size})
    for sub in GENERATED:
        directory = folder / sub
        if not directory.is_dir():
            continue
        keep = {Path(entry[key]).name for entry in entries for key in ("thumb", "large") if entry[key].startswith(sub + "/")}
        for stale in directory.glob("*.webp"):
            if stale.name not in keep:
                stale.unlink()
                print(f"removed {stale}")
    return entries


def main():
    games = {}
    if ROOT.is_dir():
        previous = load_previous()
        for folder in sorted((p for p in ROOT.iterdir() if p.is_dir()), key=lambda p: natural(p.name)):
            entries = build_game(folder, previous.get(folder.name, []))
            if entries:
                games[folder.name] = entries
    MANIFEST.write_text(json.dumps({"games": games}, indent=1, ensure_ascii=False) + "\n", "utf-8")
    total = sum(len(entries) for entries in games.values())
    print(f"manifest: {len(games)} games, {total} images")


if __name__ == "__main__":
    main()
