# 📄 PDF ChatBot

A Windows desktop application that lets you upload PDF documents and chat with them using **Google Gemini AI**. Built with Python, CustomTkinter, FAISS, and PyMuPDF.

---

## Claude Chat link 
- https://claude.ai/share/561a508e-a713-4b2e-8a1d-939b43ff6b67

## Ollama link Claude chat link
- https://claude.ai/share/449f7aed-202d-4abd-9dbc-95f6b0e3fbbc

## ✨ Features

- 📂 Upload one or multiple PDF files
- 🧠 Automatically trains AI on your PDF content
- 💬 Chat with your documents in natural language
- 💾 Trained data is saved locally — no need to retrain on next launch
- 🔑 Uses your own free Google Gemini API key
- 🪟 Clean dark-themed desktop UI
- 📦 Can be packaged as a Windows `.exe` installer

---

## 🖥️ Screenshots

> Upload PDFs → Train → Chat

| Upload Screen | Chat Screen |
|---|---|
| Add your PDFs and click Train | Ask questions, get AI answers |

---

## 🚀 Getting Started

### Prerequisites

- Python 3.12 ([download](https://www.python.org/downloads/))
- Free Google Gemini API key ([get one here](https://aistudio.google.com))

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/pdf-chatbot.git
cd pdf-chatbot

# 2. Create virtual environment
python -m venv venv

# 3. Activate virtual environment
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux

# 4. Install dependencies
pip install -r requirements.txt
```

### Run the App

```bash
python app.py
```

---

## 📖 How to Use

1. **Open the app** — `python app.py`
2. **Set your API Key** — Click 🔑 Set API Key → Enter your Gemini key → Save
3. **Add PDFs** — Click ➕ Add PDF Files → Select your documents
4. **Train** — Click 🚀 Train AI on PDFs and wait
5. **Chat** — Ask any question about your PDFs!

> ⚠️ Training is slow on the free tier (~85 chunks/minute) due to Gemini API rate limits. This is normal. The app handles it automatically.

---

## 📁 Project Structure

```
pdf-chatbot/
├── app.py              # Main application
├── requirements.txt    # Python dependencies
├── pdf_chatbot.spec    # PyInstaller build config
├── installer.iss       # Inno Setup installer script
└── README.md
```

### User Data (auto-created on first run)
```
C:\Users\<you>\PDFChatBot_Data\
├── config.json         # Stores your API key locally
├── faiss.index         # Vector index (trained data)
└── chunks.pkl          # Text chunks from PDFs
```

---

## 🔑 API Key & Rate Limits

Get a **free** Gemini API key at [aistudio.google.com](https://aistudio.google.com).

| Model | Free Limit |
|---|---|
| `gemini-embedding-001` (training) | 1,500 requests/day, 100/min |
| `gemini-1.5-flash-latest` (chat) | 1,500 requests/day |

> Quota resets daily at **midnight Pacific Time** (1:00 PM Bangladesh Time).

---

## 📦 Build Windows EXE

### Step 1 — Install PyInstaller
```bash
pip install pyinstaller
```

### Step 2 — Build
```bash
pyinstaller pdf_chatbot.spec
```
Output: `dist/PDFChatBot/` folder

### Step 3 — Create Installer
1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php)
2. Open `installer.iss` in Inno Setup
3. Press **F9** to compile
4. Output: `installer_output/PDFChatBot_Setup_v1.0.0.exe`

---

## 🛠️ Tech Stack

| Library | Purpose |
|---|---|
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) | Modern dark UI |
| [Google Generative AI](https://pypi.org/project/google-generativeai/) | Embeddings + Chat |
| [FAISS](https://github.com/facebookresearch/faiss) | Local vector search |
| [PyMuPDF](https://pymupdf.readthedocs.io/) | PDF text extraction |
| [NumPy](https://numpy.org/) | Vector math |

---

## ⚠️ Known Limitations

- Free API tier has daily and per-minute rate limits
- Training large PDFs (100+ pages) may take several minutes
- Chat answers are based only on uploaded PDF content

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

## 🙋 Author

Made by **Zahid**  
Feel free to open issues or pull requests!
