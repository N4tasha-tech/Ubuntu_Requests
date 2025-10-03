import os
import re
import shutil
import hashlib
import requests
import mimetypes
import tempfile
from time import time
from urllib.parse import urlparse, unquote

# Configuration
TARGET_DIR = "Fetched_Images"
MAX_BYTES = 10 * 1024 * 1024  # 10 MB max per image (safety)
CHUNK_SIZE = 8192
USER_AGENT = "UbuntuImageFetcher/1.0 (RespectfulFetcher)"

# Common mapping for image content types to extensions (fallback)
CONTENT_TYPE_EXT = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
    "image/svg+xml": ".svg",
    "image/tiff": ".tiff",
    "image/x-icon": ".ico",
}


def sanitize_filename(name: str) -> str:
    """Make a filename safe for the filesystem."""
    name = unquote(name or "")
    name = os.path.basename(name)
    # Replace unsafe characters with underscore
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    # Avoid empty name
    return name if name else None


def ext_from_content_type(content_type: str) -> str:
    """Return a sensible extension for an image content type."""
    if not content_type:
        return None
    c = content_type.split(";")[0].strip().lower()
    if c in CONTENT_TYPE_EXT:
        return CONTENT_TYPE_EXT[c]
    # fallback to mimetypes
    ext = mimetypes.guess_extension(c)
    return ext


def compute_file_hash(path: str) -> str:
    """Compute SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            h.update(chunk)
    return h.hexdigest()


def build_existing_hash_index(directory: str) -> dict:
    """Scan directory and return dict of hash -> filename for duplicates check."""
    hashes = {}
    if not os.path.isdir(directory):
        return hashes
    for fname in os.listdir(directory):
        fpath = os.path.join(directory, fname)
        if os.path.isfile(fpath):
            try:
                h = compute_file_hash(fpath)
                hashes[h] = fname
            except Exception:
                # skip files that we cannot hash
                pass
    return hashes


def unique_filename(directory: str, desired: str) -> str:
    """If desired already exists, append suffix to make it unique."""
    base, ext = os.path.splitext(desired)
    candidate = desired
    i = 1
    while os.path.exists(os.path.join(directory, candidate)):
        candidate = f"{base}_{i}{ext}"
        i += 1
    return candidate


def fetch_one_image(url: str, existing_hashes: dict):
    """Download a single image URL with checks and duplicate prevention."""
    url = url.strip()
    if not url:
        return

    print(f"\n→ Processing: {url}")
    headers = {"User-Agent": USER_AGENT}

    try:
        # Use stream=True to avoid loading everything into memory at once
        with requests.get(url, headers=headers, stream=True, timeout=12) as resp:
            try:
                resp.raise_for_status()
            except requests.exceptions.HTTPError as he:
                print(f"✗ HTTP error: {he} (status {resp.status_code})")
                return

            content_type = resp.headers.get("Content-Type", "")
            content_length = resp.headers.get("Content-Length")

            # Header checks (important for safety)
            if not content_type or not content_type.startswith("image/"):
                print(f"✗ Skipped: Content-Type not image/* ({content_type})")
                return

            # Check content length if provided
            if content_length:
                try:
                    size = int(content_length)
                    if size > MAX_BYTES:
                        print(f"✗ Skipped: Content-Length {size} bytes exceeds limit ({MAX_BYTES})")
                        return
                except ValueError:
                    # Ignore if not integer
                    pass

            # Decide filename
            parsed = urlparse(url)
            raw_name = sanitize_filename(parsed.path or "")
            ext = os.path.splitext(raw_name or "")[1] or ext_from_content_type(content_type)
            if not raw_name:
                # generate base name from hostname + timestamp
                base_name = parsed.netloc.replace(":", "_") + f"_{int(time())}"
                raw_name = base_name + (ext or ".jpg")
            elif not ext:
                # Add extension based on content-type
                raw_name = raw_name + (ext_from_content_type(content_type) or ".jpg")

            filename = raw_name
            os.makedirs(TARGET_DIR, exist_ok=True)

            # Stream to a temporary file while computing hash
            with tempfile.NamedTemporaryFile(delete=False, dir=TARGET_DIR, prefix="._tmp_", suffix=".part") as tmpf:
                temp_path = tmpf.name
                sha = hashlib.sha256()
                total = 0
                for chunk in resp.iter_content(CHUNK_SIZE):
                    if not chunk:
                        continue
                    tmpf.write(chunk)
                    sha.update(chunk)
                    total += len(chunk)
                    if total > MAX_BYTES:
                        tmpf.close()
                        os.remove(temp_path)
                        print(f"✗ Aborted: Download exceeded {MAX_BYTES} bytes limit")
                        return

                tmpf.flush()

            file_hash = sha.hexdigest()

            # Check duplicates by content hash
            if file_hash in existing_hashes:
                existing_name = existing_hashes[file_hash]
                # remove the temp file
                os.remove(temp_path)
                print(f"⚠ Duplicate detected. Matches existing file: {existing_name}. Skipping save.")
                return

            # pick a unique filename if needed
            final_name = unique_filename(TARGET_DIR, filename)
            final_path = os.path.join(TARGET_DIR, final_name)

            # move temp file into final location
            shutil.move(temp_path, final_path)

            # Hash index update
            existing_hashes[file_hash] = final_name

            print(f"✓ Successfully fetched: {final_name}")
            print(f"✓ Image saved to {final_path}")
            # (Headers for transparency)
            print(f"  • Content-Type: {content_type}")
            if content_length:
                print(f"  • Content-Length (reported): {content_length} bytes")
            print("  • SHA-256:", file_hash[:16], "…")

    except requests.exceptions.RequestException as e:
        print(f"✗ Connection/network error: {e}")
    except Exception as e:
        print(f"✗ Unexpected error: {e}")


def prompt_urls() -> list:
    """Prompt the user for one or more URLs; return list of clean URLs."""
    print("Enter one or more image URLs. You may separate them with commas, spaces, or new lines.")
    raw = input("URLs: ").strip()
    if not raw:
        return []
    # Split on common separators
    parts = re.split(r"[,\s]+", raw)
    return [p for p in parts if p]


def main():
    print("Welcome to the Ubuntu Image Fetcher")
    print("A tool for mindfully collecting images from the web\n")

    urls = prompt_urls()
    if not urls:
        print("No URLs provided. Exiting.")
        return

    os.makedirs(TARGET_DIR, exist_ok=True)

    # Build hash index once so we can detect duplicates
    print("Scanning existing images for duplicates (this may take a moment)...")
    existing_hashes = build_existing_hash_index(TARGET_DIR)
    print(f"Found {len(existing_hashes)} existing files in {TARGET_DIR}.\n")

    for url in urls:
        fetch_one_image(url, existing_hashes)

    print("\nConnection strengthened. Community enriched.")
if __name__ == "__main__":
    main()