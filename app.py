import io
import os
import zipfile
from flask import Flask, render_template, request, send_file
from pypdf import PdfReader, PdfWriter
import pypdfium2 as pdfium
from PIL import Image

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


@app.route('/', methods=['GET', 'POST'])
def index():
    extracted_text = None
    if request.method == 'POST':
        file = request.files.get('file')
        if file and file.filename.lower().endswith('.pdf'):
            path = os.path.join(UPLOAD_FOLDER, file.filename)
            file.save(path)
            reader = PdfReader(path)
            extracted_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    return render_template('index.html', text=extracted_text)


@app.route('/merge', methods=['POST'])
def merge_pdfs():
    files = request.files.getlist('files')
    writer = PdfWriter()
    for f in files:
        if f and f.filename.lower().endswith('.pdf'):
            p = os.path.join(UPLOAD_FOLDER, f.filename)
            f.save(p)
            writer.append(p)
    out = os.path.join(OUTPUT_FOLDER, 'merged.pdf')
    writer.write(out)
    writer.close()
    return send_file(out, as_attachment=True)


@app.route('/split', methods=['POST'])
def split_pdf():
    file = request.files.get('file')
    if not file or not file.filename.lower().endswith('.pdf'):
        return "Invalid PDF", 400
    in_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(in_path)
    reader = PdfReader(in_path)

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for i, page in enumerate(reader.pages, start=1):
            w = PdfWriter()
            w.add_page(page)
            p_buf = io.BytesIO()
            w.write(p_buf)
            zf.writestr(f"page_{i}.pdf", p_buf.getvalue())
    zip_buf.seek(0)
    return send_file(zip_buf, mimetype='application/zip', as_attachment=True, download_name='split_pages.zip')


@app.route('/pdf-to-images', methods=['POST'])
def pdf_to_images():
    file = request.files.get('file')
    if not file or not file.filename.lower().endswith('.pdf'):
        return "Invalid PDF", 400
    in_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(in_path)

    doc = pdfium.PdfDocument(in_path)
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for i in range(len(doc)):
            page = doc[i]
            bitmap = page.render(scale=2.0)
            img = bitmap.to_pil()
            img_buf = io.BytesIO()
            img.save(img_buf, format='PNG')
            zf.writestr(f"page_{i+1}.png", img_buf.getvalue())
    zip_buf.seek(0)
    return send_file(zip_buf, mimetype='application/zip', as_attachment=True, download_name='pdf_pages.zip')


@app.route('/images-to-pdf', methods=['POST'])
def images_to_pdf():
    files = request.files.getlist('files')
    imgs = []
    for f in files:
        if f and f.filename:
            im = Image.open(f.stream).convert('RGB')
            imgs.append(im)
    if not imgs:
        return "No images", 400
    out = os.path.join(OUTPUT_FOLDER, 'images_merged.pdf')
    imgs[0].save(out, save_all=True, append_images=imgs[1:])
    return send_file(out, as_attachment=True)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
