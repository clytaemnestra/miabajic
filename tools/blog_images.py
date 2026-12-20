"""Compress a blog post's images and make its thumbnail. Needs ImageMagick (`brew install imagemagick`).

    uv run python tools/blog_images.py <slug> [<slug> ...]
    uv run python tools/blog_images.py --all

For every image under static/blog/ that data/posts/<slug>.md refers to:
- JPEG photos become AVIF (quality 80: same resolution, visually the same, about half the size),
- PNG screenshots become lossless WebP (pixel-identical, smaller),
and the references in the post are updated. The original file is removed; its name is kept.
Then static/blog/thumbs/<slug>.jpg is made from the post's `image:` or else its first image,
used on /blog/ and as the social preview image (social sites don't read AVIF).
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POSTS = ROOT / "data" / "posts"
STATIC = ROOT / "static"
THUMBS = STATIC / "blog" / "thumbs"
REF = re.compile(r"/static/(blog/[^)\"'\s]+?\.(?:jpe?g|png|avif|webp|gif|svg))", re.I)


def magick(*args):
    subprocess.run(["magick", *map(str, args)], check=True)


def convert(rel):
    """Return the new path (relative to static/) for an image, converting it if needed."""
    src = STATIC / rel
    ext = src.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        dst = src.with_suffix(".avif")
        if not dst.exists():
            magick(src, "-auto-orient", "-strip", "-quality", "80", dst)
    elif ext == ".png":
        dst = src.with_suffix(".webp")
        if not dst.exists():
            magick(src, "-strip", "-define", "webp:lossless=true", "-define", "webp:method=6", dst)
    else:
        return rel
    if src.exists():
        src.unlink()
    return str(dst.relative_to(STATIC))


def process(slug):
    path = POSTS / f"{slug}.md"
    text = path.read_text(encoding="utf-8")
    refs = dict.fromkeys(REF.findall(text))
    for rel in refs:
        new = convert(rel)
        if new != rel:
            text = text.replace(f"/static/{rel}", f"/static/{new}")
    path.write_text(text, encoding="utf-8")

    feature = re.search(r"^image:\s*/static/(\S+)", text, re.M)
    first = feature.group(1) if feature else next(iter(REF.findall(text.split("\n---", 2)[-1])), None)
    thumb = THUMBS / f"{slug}.jpg"
    if first and not first.endswith(".svg"):
        THUMBS.mkdir(parents=True, exist_ok=True)
        magick(STATIC / first, "-auto-orient", "-strip", "-resize", "800x533^", "-gravity", "center",
               "-extent", "800x533", "-quality", "82", "-interlace", "JPEG", thumb)
    print(f"{slug}: {len(refs)} images, thumbnail {'yes' if thumb.exists() else 'none (no images)'}")


if __name__ == "__main__":
    slugs = [p.stem for p in sorted(POSTS.glob("*.md"))] if sys.argv[1:] == ["--all"] else sys.argv[1:]
    if not slugs:
        sys.exit(__doc__)
    for s in slugs:
        process(s)
