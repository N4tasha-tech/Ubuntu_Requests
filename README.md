## Ubuntu Image Fetcher
A Python tool for downloading images from the web, which focuses on safety, duplicate prevention, and clean file handling.

## Features
## Duplicate prevention ##
  Uses SHA-256 content hashing to prevent saving the exact same image content multiple times.
## Safety limits ##
Enforces a maximum file size ( default 10 mb ) and uses a reasonable request timeout.
 ## Content filtering ##
 Checks the http content type header, only proceeding if it indicates an image (e.g., image/jpeg, image/png).
 ## Safe filenames ##
 Sanitizes filenames from the URL path and falls back to a hostname + timestamp pattern when a name isn't available.
 ## Extension Guessing ##
Uses content-type information to ensure downloaded files have the correct extension.
## Respectful Downloading ##
Uses streaming to handle large files efficiently and identifies itself with a custom user-agent.

## How to run
The script relies on the requests library for handling HTTP requests.
Save the code as a Python file (e.g., cat.py).
Run it from your terminal.

## Usage
The script will prompt you to enter one or more image URLs.
You can separate multiple URLs with spaces, commas, or new lines.

 ## Output
All successfully fetched images are saved into the fetched_images directory in the same location as the script.

If an image file with the same name already exists, the script automatically generates a unique name (e.g., image1.jpg).

If an image file with the same content hash exists, the new download is skipped, and a message indicates the existing file that matched.

## Configuration
You can easily adjust the script by changing the constants at the top of the file.

