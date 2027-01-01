import csv
import difflib
import io
import os
import subprocess
import zipfile
from flask import Flask, Response, render_template, request, send_file
from pypdf import PdfReader, PdfWriter
import pypdfium2 as pdfium
from PIL import Image
import pdfplumber
from reportlab.pdfgen import canvas

app = Flask(__name__)
UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "outputs"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


def save_upload(file_obj):
    path = os.path.join(UPLOAD_FOLDER, file_obj.filename)
    file_obj.save(path)
    return path


def parse_pages(spec, total):
    idxs = []
    for part in spec.split(","):
        part = part.strip()
        if part.isdigit():
            p = int(part) - 1
            if 0 <= p < total:
                idxs.append(p)
    return idxs


def libreoffice_convert(input_path, target_ext):
    subprocess.run(
        [
            "libreoffice",
            "--headless",
            "--convert-to",
            target_ext,
            input_path,
            "--outdir",
            OUTPUT_FOLDER,
        ],
        check=True,
    )
    base = os.path.splitext(os.path.basename(input_path))[0]
    return os.path.join(OUTPUT_FOLDER, f"{base}.{target_ext}")


@app.route("/")
def index():
    return render_template("index.html", output=None)


@app.route("/robots.txt")
def robots_txt():
    content = "User-agent: *\nAllow: /\nSitemap: https://socialabe.com/sitemap.xml\n"
    return Response(content, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://socialabe.com/</loc>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>"""
    return Response(xml, mimetype="application/xml")


@app.route("/tool/extract-text", methods=["POST"])
def extract_text():
    reader = PdfReader(save_upload(request.files["file"]))
    text = "\n\n".join(p.extract_text() or "" for p in reader.pages)
    return render_template("index.html", output=text)


@app.route("/tool/merge-pdf", methods=["POST"])
def merge_pdf():
    writer = PdfWriter()
    for f in request.files.getlist("files"):
        writer.append(save_upload(f))
    out = os.path.join(OUTPUT_FOLDER, "merged.pdf")
    writer.write(out)
    writer.close()
    return send_file(out, as_attachment=True)


@app.route("/tool/split-pdf", methods=["POST"])
def split_pdf():
    reader = PdfReader(save_upload(request.files["file"]))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, page in enumerate(reader.pages, 1):
            w = PdfWriter()
            w.add_page(page)
            pb = io.BytesIO()
            w.write(pb)
            zf.writestr(f"page_{i}.pdf", pb.getvalue())
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name="split.zip")


@app.route("/tool/remove-pages", methods=["POST"])
def remove_pages():
    reader = PdfReader(save_upload(request.files["file"]))
    remove_set = set(parse_pages(request.form["pages"], len(reader.pages)))
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i not in remove_set:
            writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "removed.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/extract-pages", methods=["POST"])
def extract_pages():
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for i in parse_pages(request.form["pages"], len(reader.pages)):
        writer.add_page(reader.pages[i])
    out = os.path.join(OUTPUT_FOLDER, "extracted.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/organize-pdf", methods=["POST"])
def organize_pdf():
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for i in parse_pages(request.form["order"], len(reader.pages)):
        writer.add_page(reader.pages[i])
    out = os.path.join(OUTPUT_FOLDER, "organized.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/compress-pdf", methods=["POST"])
@app.route("/tool/repair-pdf", methods=["POST"])
def compress_or_repair():
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for page in reader.pages:
        page.compress_content_streams()
        writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "optimized.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/jpg-to-pdf", methods=["POST"])
def jpg_to_pdf():
    imgs = [Image.open(f.stream).convert("RGB") for f in request.files.getlist("files")]
    out = os.path.join(OUTPUT_FOLDER, "images.pdf")
    imgs[0].save(out, save_all=True, append_images=imgs[1:])
    return send_file(out, as_attachment=True)


@app.route("/tool/word-to-pdf", methods=["POST"])
@app.route("/tool/ppt-to-pdf", methods=["POST"])
@app.route("/tool/excel-to-pdf", methods=["POST"])
def office_to_pdf():
    path = save_upload(request.files["file"])
    out = libreoffice_convert(path, "pdf")
    return send_file(out, as_attachment=True)


@app.route("/tool/pdf-to-jpg", methods=["POST"])
def pdf_to_jpg():
    doc = pdfium.PdfDocument(save_upload(request.files["file"]))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i in range(len(doc)):
            img = doc[i].render(scale=2.0).to_pil().convert("RGB")
            ib = io.BytesIO()
            img.save(ib, format="JPEG", quality=90)
            zf.writestr(f"page_{i+1}.jpg", ib.getvalue())
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name="pages_jpg.zip")


@app.route("/tool/pdf-to-word", methods=["POST"])
def pdf_to_word_lo():
    path = save_upload(request.files["file"])
    out = libreoffice_convert(path, "docx")
    return send_file(out, as_attachment=True)


@app.route("/tool/pdf-to-excel", methods=["POST"])
def pdf_to_excel_lo():
    path = save_upload(request.files["file"])
    buf = io.StringIO()
    writer = csv.writer(buf)
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                for row in table:
                    writer.writerow(row)
    return send_file(
        io.BytesIO(buf.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="tables.csv",
    )


@app.route("/tool/rotate-pdf", methods=["POST"])
def rotate_pdf():
    angle = int(request.form.get("angle", 90))
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for page in reader.pages:
        page.rotate(angle)
        writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "rotated.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/page-numbers", methods=["POST"])
def page_numbers():
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for i, page in enumerate(reader.pages, 1):
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=(w, h))
        c.setFont("Helvetica", 10)
        c.drawString(w / 2 - 15, 20, f"Page {i}")
        c.save()
        packet.seek(0)
        page.merge_page(PdfReader(packet).pages[0])
        writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "numbered.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/watermark", methods=["POST"])
def watermark():
    text = request.form.get("text", "CONFIDENTIAL")
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for page in reader.pages:
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=(w, h))
        c.setFont("Helvetica-Bold", 40)
        c.setFillColorRGB(0.6, 0.6, 0.6, alpha=0.3)
        c.saveState()
        c.translate(w / 2, h / 2)
        c.rotate(45)
        c.drawCentredString(0, 0, text)
        c.restoreState()
        c.save()
        packet.seek(0)
        page.merge_page(PdfReader(packet).pages[0])
        writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "watermarked.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/crop-pdf", methods=["POST"])
def crop_pdf():
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    margin = 36
    for page in reader.pages:
        page.mediabox.lower_left = (float(page.mediabox.left) + margin, float(page.mediabox.bottom) + margin)
        page.mediabox.upper_right = (float(page.mediabox.right) - margin, float(page.mediabox.top) - margin)
        writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "cropped.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/pdf-forms", methods=["POST"])
def pdf_forms():
    reader = PdfReader(save_upload(request.files["file"]))
    fields = reader.get_form_text_fields()
    out_text = "\n".join(f"{k}: {v}" for k, v in fields.items()) if fields else "No fillable form fields found."
    return render_template("index.html", output=out_text)


@app.route("/tool/unlock-pdf", methods=["POST"])
def unlock_pdf():
    reader = PdfReader(save_upload(request.files["file"]))
    reader.decrypt(request.form["password"])
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    out = os.path.join(OUTPUT_FOLDER, "unlocked.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/protect-pdf", methods=["POST"])
def protect_pdf():
    reader = PdfReader(save_upload(request.files["file"]))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt(request.form["password"])
    out = os.path.join(OUTPUT_FOLDER, "protected.pdf")
    writer.write(out)
    return send_file(out, as_attachment=True)


@app.route("/tool/compare-pdf", methods=["POST"])
def compare_pdf():
    t1 = "\n".join(p.extract_text() or "" for p in PdfReader(save_upload(request.files["file1"])).pages).splitlines()
    t2 = "\n".join(p.extract_text() or "" for p in PdfReader(save_upload(request.files["file2"])).pages).splitlines()
    diff = "\n".join(difflib.unified_diff(t1, t2, fromfile="file1", tofile="file2", lineterm=""))
    return render_template("index.html", output=diff or "No text differences found.")


@app.route("/tool/pdf-to-markdown", methods=["POST"])
def pdf_to_markdown():
    reader = PdfReader(save_upload(request.files["file"]))
    md = "\n\n".join(
        f"## Page {i+1}\n\n{p.extract_text() or ''}"
        for i, p in enumerate(reader.pages)
    )
    return send_file(
        io.BytesIO(md.encode("utf-8")),
        mimetype="text/markdown",
        as_attachment=True,
        download_name="output.md",
    )


@app.route("/tool/<tool_name>", methods=["POST"])
def fallback_tools(tool_name):
    return render_template(
        "index.html",
        output=f"{tool_name} requires extra server binary (LibreOffice/Tesseract) or API key on Render.",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
