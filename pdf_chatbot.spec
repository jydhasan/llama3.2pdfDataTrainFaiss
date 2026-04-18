# pdf_chatbot.spec
# Run: pyinstaller pdf_chatbot.spec

from PyInstaller.utils.hooks import collect_all, collect_submodules

block_cipher = None

google_datas, google_binaries, google_hiddenimports = collect_all('google.generativeai')
ctk_datas, _, ctk_hiddenimports = collect_all('customtkinter')

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=google_binaries,
    datas=google_datas + ctk_datas,
    hiddenimports=(
        google_hiddenimports
        + ctk_hiddenimports
        + collect_submodules('google.generativeai')
        + collect_submodules('grpc')
        + [
            'fitz',
            'faiss',
            'numpy',
            'pickle',
            'httpx',
            'httpcore',
            'anyio',
            'sniffio',
            'posthog',
            'backoff',
        ]
    ),
    hookspath=[],
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy', 'chromadb'],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PDFChatBot',
    debug=False,
    strip=False,
    upx=True,
    console=False,
    icon='icon.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name='PDFChatBot',
)
