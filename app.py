import os
from flask import Flask, render_template, request, send_file
from pypdf import PdfReader, PdfWriter

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "outputs")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_file():
    if "file" not in request.files or request.files["file"].filename == "":
        return "कोई फ़ाइल नहीं चुनी गई", 400
    f = request.files["file"]
    path = os.path.join(UPLOAD_FOLDER, f.filename)
    f.save(path)

    reader = PdfReader(path)
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    txt_name = os.path.splitext(f.filename)[0] + ".txt"
    txt_path = os.path.join(OUTPUT_FOLDER, txt_name)
    with open(txt_path, "w", encoding="utf-8") as out:
        out.write(text)

    return f"पेज: {len(reader.pages)} | <a href='/download/{txt_name}'>TXT डाउनलोड करें</a><pre>{text[:1500]}</pre>"

@app.route("/merge", methods=["POST"])
def merge_pdfs():
    files = [f for f in request.files.getlist("files") if f.filename]
    if len(files) < 2:
        return "कम से कम 2 PDF चुनें", 400
    writer = PdfWriter()
    for f in files:
        p = os.path.join(UPLOAD_FOLDER, f.filename)
        f.save(p)
        reader = PdfReader(p)
        for page in reader.pages:
            writer.add_page(page)
    out_name = "merged.pdf"
    out_path = os.path.join(OUTPUT_FOLDER, out_name)
    with open(out_path, "wb") as out:
        writer.write(out)
    return f"मर्ज हो गया: <a href='/download/{out_name}'>merged.pdf डाउनलोड करें</a>"

@app.route("/split", methods=["POST"])
def split_pdf():
    f = request.files.get("file")
    pages_raw = request.form.get("pages", "").strip()
    if not f or not f.filename or not pages_raw:
        return "PDF और पेज नंबर (जैसे 1,2,3) दें", 400
    p = os.path.join(UPLOAD_FOLDER, f.filename)
    f.save(p)
    reader = PdfReader(p)
    writer = PdfWriter()
    for part in pages_raw.split(","):
        idx = int(part.strip()) - 1
        if 0 <= idx < len(reader.pages):
            writer.add_page(reader.pages[idx])
    out_name = "extracted.pdf"
    out_path = os.path.join(OUTPUT_FOLDER, out_name)
    with open(out_path, "wb") as out:
        writer.write(out)
    return f"पेज निकल गए: <a href='/download/{out_name}'>extracted.pdf डाउनलोड करें</a>"

@app.route("/download/<filename>")
def download_file(filename):
    safe = os.path.basename(filename)
    return send_file(os.path.join(OUTPUT_FOLDER, safe), as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)