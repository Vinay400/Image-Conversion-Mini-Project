### Image Converter & Resizer GUI

A modern, user-friendly desktop app for converting and resizing images, built with Python and tkinter. Includes optional Cloudinary upload and Firebase login/metadata.

## Features

- **Multiple format support**: JPEG/JPG, PNG, WebP, GIF, TIFF/TIF, BMP, ICO, PPM/PGM/PBM, PDF, and more (depends on your Pillow build)
- **High-quality resizing**: LANCZOS resampling, custom width/height
- **Quality controls**:
  - **JPEG**: quality, optimize, progressive
  - **PNG**: compression level (mapped from quality), optimize
  - **WebP**: quality, optional lossless
  - **TIFF**: compression method selection (none, lzw, packbits, deflate, jpeg)
  - **GIF**: optionally save all frames
- **Live preview**: thumbnail preview with image info
- **Responsive UI**: threaded conversion with progress indicator
- **Error hints**: friendly guidance for missing codecs or extras (e.g., HEIF, JPEG2000)
- **Theming**: Light/Dark toggle
- **Cloud uploads (optional)**:
  - Cloudinary upload with URL copy + open in browser
  - Firebase Auth login and Firestore metadata write (if configured)

## Quick Start

### Prerequisites
- Python 3.8+ recommended
- Windows/Mac/Linux

### Install dependencies
```bash
pip install -r requirements.txt
```

### Run
```bash
python app_gui.py
```

## Using the App
1. Click "Browse" to select an image.
2. Choose an output format from the dropdown.
3. Optionally set Width/Height to resize.
4. Adjust Quality/Options (varies by format).
5. Toggle Cloud options (Cloudinary) if desired.
6. Click "Convert Image".
7. Output is saved next to the input as `<name>_converted.<ext>`.

## Optional Cloud Setup

### Cloudinary
1. Create `cloudinary_config.json` beside `app_gui.py` with:
   ```json
   {
     "cloud_name": "your_cloud",
     "api_key": "your_key",
     "api_secret": "your_secret"
   }
   ```
2. In the app, check "Upload to Cloudinary" before converting.
3. On success, the secure URL is shown and copied to clipboard.

### Firebase (optional)
Used for email/password login and writing upload metadata to Firestore; supports Storage uploads if enabled in code.

1. Create `firebase_config.json` beside `app_gui.py` with standard Web config:
   ```json
   {
     "apiKey": "...",
     "authDomain": "<project>.firebaseapp.com",
     "projectId": "<project>",
     "storageBucket": "<project>.appspot.com",
     "appId": "..."
   }
   ```
   - If your bucket ends with `.firebasestorage.app`, it will be auto-adjusted to `.appspot.com` for the SDK used.
   - `databaseURL` is auto-filled if missing.
2. Click "Login" in the app header to sign in.
3. When logged in, conversions may upload to Firebase Storage (if enabled in the UI/code) and a Firestore document is written to `uploads` with basic metadata.

## Supported Formats

- Input: Most formats supported by your Pillow build
- Output: JPEG, PNG, WebP, GIF, TIFF, BMP, ICO, PDF, PPM family, etc.

Extras:
- HEIF/HEIC: `pip install pillow-heif`
- JPEG 2000: Requires Pillow built with OpenJPEG

## Troubleshooting
- "Format not available": Your Pillow build lacks that encoder. Reinstall Pillow with the needed libraries.
- HEIF/HEIC errors: Install `pillow-heif` and retry.
- JPEG 2000 errors: Ensure OpenJPEG support in your Pillow build.
- Firebase not configured: Add `firebase_config.json`; see diagnostics in the error dialog.
- Cloudinary missing: Add `cloudinary_config.json` with correct credentials.

## Tech Stack
- tkinter (GUI)
- Pillow (image processing)
- threading (responsive UI)
- requests (Firestore REST)
- cloudinary (Cloudinary uploads)
- pyrebase4 (Firebase Auth/Storage)

## Project Structure
```
├── app_gui.py                 # Main GUI application
├── requirements.txt           # Python dependencies
├── README.md                  # This file
├── cloudinary_config.json     # Optional Cloudinary config (not committed)
├── firebase_config.json       # Optional Firebase config (not committed)
└── Figure_3_converted.png     # Example output (optional)
```

## License
MIT or as specified by your project needs.
