"""
PDF Chatbot Desktop Application
Uses nomic-embed-text for fast embeddings + llama3.2 for chat.
Uses FAISS + pickle for local vector storage.
"""

import os
import time
import threading
from tkinter import filedialog, messagebox
import customtkinter as ctk
import fitz  # PyMuPDF
import faiss
import numpy as np
import pickle
import requests

# ── App config ───────────────────────────────────────────────────────────────
APP_NAME    = "PDF ChatBot"
APP_VERSION = "1.0.0"
DATA_DIR    = os.path.join(os.path.expanduser("~"), "PDFChatBot_Data")
INDEX_FILE  = os.path.join(DATA_DIR, "faiss.index")
CHUNKS_FILE = os.path.join(DATA_DIR, "chunks.pkl")

OLLAMA_BASE_URL = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"  # fast, lightweight — only for embedding
CHAT_MODEL  = "llama3.2"          # only for chat/answering
EMBED_DIM   = 768                 # nomic-embed-text output dimension

# Chunk config
CHUNK_SIZE    = 800
CHUNK_OVERLAP = 100
MIN_CHUNK_LEN = 80

os.makedirs(DATA_DIR, exist_ok=True)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ── Ollama helpers ────────────────────────────────────────────────────────────
def get_embedding(text: str) -> list:
    """Fast embedding via nomic-embed-text."""
    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=60
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def chat_with_ollama(prompt: str) -> str:
    """Chat via llama3.2."""
    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/generate",
        json={"model": CHAT_MODEL, "prompt": prompt, "stream": False},
        timeout=300
    )
    resp.raise_for_status()
    return resp.json().get("response", "")


def check_ollama_running() -> bool:
    try:
        return requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5).status_code == 200
    except Exception:
        return False


def get_available_models() -> list:
    try:
        data = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5).json()
        return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


def model_available(name: str, models: list) -> bool:
    return any(name in m for m in models)


# ── PDF extraction ────────────────────────────────────────────────────────────
def extract_text_from_pdf(pdf_path: str) -> list:
    chunks = []
    doc = fitz.open(pdf_path)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text("text").strip()
        if not text:
            continue
        start = 0
        while start < len(text):
            chunk = text[start:start + CHUNK_SIZE].strip()
            if len(chunk) >= MIN_CHUNK_LEN:
                chunks.append({
                    "page":   page_num + 1,
                    "text":   chunk,
                    "source": os.path.basename(pdf_path)
                })
            start += CHUNK_SIZE - CHUNK_OVERLAP
    doc.close()
    return chunks


# ── FAISS vector store ────────────────────────────────────────────────────────
class FAISSStore:
    def __init__(self):
        self.index  = faiss.IndexFlatIP(EMBED_DIM)
        self.chunks = []

    def add(self, embeddings: list, chunks: list):
        vecs = np.array(embeddings, dtype="float32")
        faiss.normalize_L2(vecs)
        self.index.add(vecs)
        self.chunks.extend(chunks)

    def search(self, query_emb: list, k: int = 5):
        vec = np.array([query_emb], dtype="float32")
        faiss.normalize_L2(vec)
        k = min(k, self.index.ntotal)
        if k == 0:
            return []
        _, indices = self.index.search(vec, k)
        return [self.chunks[i] for i in indices[0] if i >= 0]

    def save(self):
        faiss.write_index(self.index, INDEX_FILE)
        with open(CHUNKS_FILE, "wb") as f:
            pickle.dump(self.chunks, f)

    def load(self) -> bool:
        if os.path.exists(INDEX_FILE) and os.path.exists(CHUNKS_FILE):
            self.index = faiss.read_index(INDEX_FILE)
            with open(CHUNKS_FILE, "rb") as f:
                self.chunks = pickle.load(f)
            return self.index.ntotal > 0
        return False

    def reset(self):
        self.index  = faiss.IndexFlatIP(EMBED_DIM)
        self.chunks = []
        for path in [INDEX_FILE, CHUNKS_FILE]:
            if os.path.exists(path):
                os.remove(path)

    @property
    def count(self):
        return self.index.ntotal


# ── Main Application ──────────────────────────────────────────────────────────
class PDFChatApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("900x680")
        self.minsize(700, 520)

        self.pdf_files     = []
        self.store         = FAISSStore()
        self.is_trained    = False
        self._train_cancel = False

        self._build_ui()

        if self.store.load():
            self.is_trained = True
            self._show_chat_view()
            self._add_system_msg(
                f"✅ Loaded existing knowledge base ({self.store.count} chunks).\n\n"
                f"Embed: {EMBED_MODEL}  •  Chat: {CHAT_MODEL}\n\nAsk me anything!"
            )
        else:
            self._show_upload_view()

        threading.Thread(target=self._check_ollama, daemon=True).start()

    # ── Startup check ─────────────────────────────────────────────────────────
    def _check_ollama(self):
        if not check_ollama_running():
            self.after(0, lambda: messagebox.showwarning(
                "Ollama Not Running",
                "Cannot connect to Ollama at localhost:11434.\n\n"
                "Please start Ollama and pull these models:\n"
                f"  ollama pull {EMBED_MODEL}\n"
                f"  ollama pull {CHAT_MODEL}"
            ))
            self.after(0, self._set_status_label, False, "🔴 Ollama Offline")
            return

        models  = get_available_models()
        missing = [m for m in [EMBED_MODEL, CHAT_MODEL] if not model_available(m, models)]

        if missing:
            msg = "Missing models — run in terminal:\n" + \
                  "\n".join(f"  ollama pull {m}" for m in missing)
            self.after(0, lambda: messagebox.showwarning("Missing Models", msg))
            self.after(0, self._set_status_label, False,
                       f"🔴 Missing: {', '.join(missing)}")
        else:
            self.after(0, self._set_status_label, True,
                       f"🟢 {EMBED_MODEL} + {CHAT_MODEL} ready")

    def _set_status_label(self, ok: bool, text: str):
        self.ollama_lbl.configure(
            text=text, text_color="#4caf50" if ok else "#ef5350")

    # ── Build UI ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        hdr = ctk.CTkFrame(self, height=58, corner_radius=0,
                           fg_color=("#1a1a2e", "#0d0d1a"))
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_propagate(False)
        hdr.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            hdr, text="📄 PDF ChatBot",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#4fc3f7"
        ).grid(row=0, column=0, padx=20, pady=14)

        self.ollama_lbl = ctk.CTkLabel(
            hdr, text="⏳ Checking Ollama...",
            text_color="gray", font=ctk.CTkFont(size=12))
        self.ollama_lbl.grid(row=0, column=1, padx=8, sticky="w")

        ctk.CTkButton(
            hdr, text="🔄 Reset", width=85, height=32,
            fg_color="#b71c1c", hover_color="#c62828",
            command=self._reset_db
        ).grid(row=0, column=2, padx=(0, 16), pady=14)

        self.main = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.main.grid(row=1, column=0, sticky="nsew")
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(0, weight=1)

        self.upload_frame = ctk.CTkFrame(self.main, fg_color="transparent")
        self.upload_frame.grid(row=0, column=0, sticky="nsew")
        self._build_upload_view()

        self.chat_frame = ctk.CTkFrame(self.main, fg_color="transparent")
        self.chat_frame.grid(row=0, column=0, sticky="nsew")
        self._build_chat_view()

    # ── Upload view ───────────────────────────────────────────────────────────
    def _build_upload_view(self):
        f = self.upload_frame
        f.grid_columnconfigure(0, weight=1)
        f.grid_rowconfigure(2, weight=1)

        card = ctk.CTkFrame(f, fg_color=("#1e2a35", "#1e2a35"),
                            corner_radius=16, border_width=2,
                            border_color="#37474f")
        card.grid(row=0, column=0, padx=40, pady=(28, 10), sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text="📂", font=ctk.CTkFont(size=46)).grid(
            row=0, column=0, pady=(20, 4))
        ctk.CTkLabel(card, text="Add your PDF files",
                     font=ctk.CTkFont(size=18, weight="bold")).grid(row=1, column=0)
        ctk.CTkLabel(card,
                     text="Select one or multiple PDF documents to train the AI",
                     text_color="gray").grid(row=2, column=0, pady=(4, 14))
        ctk.CTkButton(
            card, text="➕  Add PDF Files", height=42,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#0277bd", hover_color="#0288d1",
            command=self._add_pdfs
        ).grid(row=3, column=0, pady=(0, 20))

        lhdr = ctk.CTkFrame(f, fg_color="transparent")
        lhdr.grid(row=1, column=0, padx=40, sticky="ew")
        lhdr.grid_columnconfigure(0, weight=1)

        self.file_count_lbl = ctk.CTkLabel(
            lhdr, text="No files selected",
            text_color="gray", font=ctk.CTkFont(size=13))
        self.file_count_lbl.grid(row=0, column=0, sticky="w")

        ctk.CTkButton(lhdr, text="Clear All", width=78, height=28,
                      fg_color="transparent", text_color="gray",
                      hover_color="#37474f",
                      command=self._clear_files).grid(row=0, column=1)

        self.file_list = ctk.CTkScrollableFrame(
            f, fg_color=("#1a1a2e", "#12121f"), corner_radius=10)
        self.file_list.grid(row=2, column=0, padx=40, pady=(4, 8), sticky="nsew")
        self.file_list.grid_columnconfigure(0, weight=1)

        pf = ctk.CTkFrame(f, fg_color="transparent")
        pf.grid(row=3, column=0, padx=40, sticky="ew")
        pf.grid_columnconfigure(0, weight=1)

        self.progress_bar = ctk.CTkProgressBar(pf)
        self.progress_bar.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        self.progress_bar.set(0)
        self.progress_bar.grid_remove()

        self.status_lbl = ctk.CTkLabel(pf, text="", text_color="#4fc3f7",
                                       font=ctk.CTkFont(size=12))
        self.status_lbl.grid(row=1, column=0)

        btn_row = ctk.CTkFrame(f, fg_color="transparent")
        btn_row.grid(row=4, column=0, padx=40, pady=(0, 28), sticky="ew")
        btn_row.grid_columnconfigure(0, weight=1)

        self.submit_btn = ctk.CTkButton(
            btn_row, text="🚀  Train AI on PDFs", height=48,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color="#1b5e20", hover_color="#2e7d32",
            command=self._start_training)
        self.submit_btn.grid(row=0, column=0, sticky="ew")

        self.cancel_btn = ctk.CTkButton(
            btn_row, text="⛔ Cancel Training", height=36,
            font=ctk.CTkFont(size=12),
            fg_color="#37474f", hover_color="#b71c1c",
            command=self._cancel_training)
        self.cancel_btn.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.cancel_btn.grid_remove()

    # ── Chat view ─────────────────────────────────────────────────────────────
    def _build_chat_view(self):
        f = self.chat_frame
        f.grid_columnconfigure(0, weight=1)
        f.grid_rowconfigure(0, weight=1)

        self.chat_display = ctk.CTkTextbox(
            f, wrap="word", state="disabled",
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=("#12121f", "#0a0a14"),
            text_color="#e0e0e0", corner_radius=0)
        self.chat_display.grid(row=0, column=0, sticky="nsew")

        bar = ctk.CTkFrame(f, height=64, corner_radius=0,
                           fg_color=("#1a1a2e", "#0d0d1a"))
        bar.grid(row=1, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_columnconfigure(0, weight=1)

        self.chat_input = ctk.CTkEntry(
            bar, placeholder_text="Ask a question about your PDFs...",
            height=40, font=ctk.CTkFont(size=13),
            fg_color="#1e2a35", border_color="#37474f")
        self.chat_input.grid(row=0, column=0, padx=(16, 8), pady=12, sticky="ew")
        self.chat_input.bind("<Return>", lambda e: self._send_message())

        self.send_btn = ctk.CTkButton(
            bar, text="Send ➤", width=90, height=40,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#0277bd", hover_color="#0288d1",
            command=self._send_message)
        self.send_btn.grid(row=0, column=1, padx=(0, 8), pady=12)

        ctk.CTkButton(
            bar, text="📄 Add More PDFs", width=130, height=40,
            fg_color="#263238", hover_color="#37474f",
            command=self._show_upload_view
        ).grid(row=0, column=2, padx=(0, 16), pady=12)

    # ── View switching ────────────────────────────────────────────────────────
    def _show_upload_view(self):
        self.chat_frame.grid_remove()
        self.upload_frame.grid()

    def _show_chat_view(self):
        self.upload_frame.grid_remove()
        self.chat_frame.grid()

    # ── File management ───────────────────────────────────────────────────────
    def _add_pdfs(self):
        files = filedialog.askopenfilenames(
            title="Select PDF Files", filetypes=[("PDF files", "*.pdf")])
        for f in files:
            if f not in self.pdf_files:
                self.pdf_files.append(f)
        self._refresh_file_list()

    def _clear_files(self):
        self.pdf_files.clear()
        self._refresh_file_list()

    def _remove_file(self, idx: int):
        if 0 <= idx < len(self.pdf_files):
            self.pdf_files.pop(idx)
            self._refresh_file_list()

    def _refresh_file_list(self):
        for w in self.file_list.winfo_children():
            w.destroy()
        n = len(self.pdf_files)
        self.file_count_lbl.configure(
            text=f"{n} file(s) selected" if n else "No files selected")
        for i, path in enumerate(self.pdf_files):
            row = ctk.CTkFrame(self.file_list, fg_color=("#1e2a35", "#1a1f2e"),
                               corner_radius=8)
            row.grid(row=i, column=0, sticky="ew", pady=3, padx=4)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text="📄", font=ctk.CTkFont(size=15)).grid(
                row=0, column=0, padx=(10, 6), pady=8)
            ctk.CTkLabel(row, text=os.path.basename(path),
                         font=ctk.CTkFont(size=12), anchor="w").grid(
                row=0, column=1, sticky="ew")
            ctk.CTkButton(row, text="✕", width=28, height=28,
                          fg_color="transparent", text_color="gray",
                          hover_color="#c62828",
                          command=lambda i=i: self._remove_file(i)).grid(
                row=0, column=2, padx=8)

    # ── Training ──────────────────────────────────────────────────────────────
    def _start_training(self):
        if not self.pdf_files:
            messagebox.showwarning("No Files", "Please add at least one PDF file.")
            return
        if not check_ollama_running():
            messagebox.showerror("Ollama Offline",
                                 "Cannot reach Ollama at localhost:11434.\n"
                                 "Please start Ollama first.")
            return
        self._train_cancel = False
        self.submit_btn.configure(state="disabled", text="Training...")
        self.cancel_btn.grid()
        self.progress_bar.grid()
        self.progress_bar.set(0)
        threading.Thread(target=self._train_worker, daemon=True).start()

    def _cancel_training(self):
        self._train_cancel = True
        self._set_status("⛔ Cancelling...")

    def _train_worker(self):
        try:
            all_chunks = []
            for i, path in enumerate(self.pdf_files):
                if self._train_cancel:
                    self.after(0, self._on_training_cancelled)
                    return
                self._set_status(f"📄 Reading: {os.path.basename(path)}")
                all_chunks.extend(extract_text_from_pdf(path))
                self._set_progress((i + 1) / len(self.pdf_files) * 0.1)

            total = len(all_chunks)
            self._set_status(f"🧠 {total} chunks — embedding with {EMBED_MODEL}...")

            embeddings = []
            times      = []
            start_all  = time.time()

            for j, chunk in enumerate(all_chunks):
                if self._train_cancel:
                    self.after(0, self._on_training_cancelled)
                    return

                t0  = time.time()
                emb = get_embedding(chunk["text"])
                embeddings.append(emb)
                elapsed = time.time() - t0
                times.append(elapsed)

                avg_time  = sum(times) / len(times)
                remaining = int(avg_time * (total - j - 1))
                mins, secs = divmod(remaining, 60)

                self._set_status(
                    f"🧠 Embedding {j + 1}/{total}  •  "
                    f"~{mins}m {secs}s remaining  •  "
                    f"{elapsed:.2f}s/chunk"
                )
                self._set_progress(0.1 + (j + 1) / total * 0.8)

            self._set_status("💾 Saving to local index...")
            self.store.add(embeddings, all_chunks)
            self.store.save()
            self._set_progress(1.0)
            self.is_trained = True

            total_time = int(time.time() - start_all)
            mins, secs = divmod(total_time, 60)
            self.after(0, self._on_training_done, total, mins, secs)

        except Exception as e:
            self.after(0, self._on_training_error, str(e))

    def _on_training_done(self, count: int, mins: int, secs: int):
        self.submit_btn.configure(state="normal", text="🚀  Train AI on PDFs")
        self.cancel_btn.grid_remove()
        self.progress_bar.grid_remove()
        self._set_status("")
        self._show_chat_view()
        self._add_system_msg(
            f"✅ Training complete in {mins}m {secs}s!\n"
            f"Indexed {count} chunks from {len(self.pdf_files)} PDF(s).\n\n"
            f"Ask me anything about your documents!"
        )

    def _on_training_cancelled(self):
        self.submit_btn.configure(state="normal", text="🚀  Train AI on PDFs")
        self.cancel_btn.grid_remove()
        self.progress_bar.grid_remove()
        self._set_status("")
        messagebox.showinfo("Cancelled", "Training was cancelled.")

    def _on_training_error(self, err: str):
        self.submit_btn.configure(state="normal", text="🚀  Train AI on PDFs")
        self.cancel_btn.grid_remove()
        self.progress_bar.grid_remove()
        self._set_status("")
        messagebox.showerror("Training Error", f"Error:\n\n{err}")

    def _set_status(self, text: str):
        self.after(0, lambda: self.status_lbl.configure(text=text))

    def _set_progress(self, val: float):
        self.after(0, lambda: self.progress_bar.set(val))

    # ── Chat ──────────────────────────────────────────────────────────────────
    def _send_message(self):
        q = self.chat_input.get().strip()
        if not q:
            return
        if not self.is_trained:
            messagebox.showinfo("Info", "Please train the AI on PDFs first.")
            return
        self.chat_input.delete(0, "end")
        self._add_user_msg(q)
        self.send_btn.configure(state="disabled", text="…")
        threading.Thread(target=self._query_worker, args=(q,), daemon=True).start()

    def _query_worker(self, question: str):
        try:
            # embedding with nomic-embed-text (fast)
            q_emb   = get_embedding(question)
            results = self.store.search(q_emb, k=5)

            context_parts = []
            sources = set()
            for chunk in results:
                context_parts.append(
                    f"[Source: {chunk['source']}, Page {chunk['page']}]\n{chunk['text']}"
                )
                sources.add(f"{chunk['source']} (p.{chunk['page']})")

            context = "\n\n---\n\n".join(context_parts)
            prompt  = f"""You are a helpful assistant that answers questions based ONLY on the provided PDF content.

CONTEXT FROM PDFs:
{context}

QUESTION: {question}

Instructions:
- Answer based only on the context above
- If the answer is not found, say: "I couldn't find this in the uploaded PDFs"
- Be concise and accurate
- Mention the source document and page number when relevant

ANSWER:"""

            # chat with llama3.2
            answer   = chat_with_ollama(prompt)
            src_note = ""
            if sources:
                src_note = "\n\n📎 Sources: " + ", ".join(sorted(sources))
            self.after(0, self._add_bot_msg, answer + src_note)

        except Exception as e:
            self.after(0, self._add_bot_msg, f"❌ Error: {e}")
        finally:
            self.after(0, lambda: self.send_btn.configure(
                state="normal", text="Send ➤"))

    # ── Chat display helpers ──────────────────────────────────────────────────
    def _add_system_msg(self, text: str):
        self._append(f"\n🤖 System\n{text}\n")

    def _add_user_msg(self, text: str):
        self._append(f"\n👤 You\n{text}\n")

    def _add_bot_msg(self, text: str):
        self._append(f"\n🤖 Assistant\n{text}\n")

    def _append(self, text: str):
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", text)
        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")

    # ── Reset ─────────────────────────────────────────────────────────────────
    def _reset_db(self):
        if not messagebox.askyesno("Reset Database",
                                   "This will delete all trained data. Are you sure?"):
            return
        self.store.reset()
        self.is_trained = False
        self.pdf_files.clear()
        self._refresh_file_list()
        self._show_upload_view()
        self._set_status("")


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = PDFChatApp()
    app.mainloop()
