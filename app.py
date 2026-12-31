import os
from flask import Flask, render_template, request, send_file
from pypdf import PdfReader, PdfWriter
from pdf2docx import Converter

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
            input_path = os.path.join(UPLOAD_FOLDER, file.filename)
            file.save(input_path)

            reader = PdfReader(input_path)
            extracted_text = "\n".join(page.extract_text() or "" for page in reader.pages)

    return render_template('index.html', text=extracted_text)


@app.route('/merge', methods=['POST'])
def merge_pdfs():
    files = request.files.getlist('files')
    writer = PdfWriter()

    for file in files:
        if file and file.filename.lower().endswith('.pdf'):
            input_path = os.path.join(UPLOAD_FOLDER, file.filename)
            file.save(input_path)
            writer.append(input_path)

    output_path = os.path.join(OUTPUT_FOLDER, 'merged.pdf')
    writer.write(output_path)
    writer.close()

    return send_file(output_path, as_attachment=True)


@app.route('/pdf-to-word', methods=['POST'])
def pdf_to_word():
    file = request.files.get('file')
    if not file or not file.filename.lower().endswith('.pdf'):
        return "Invalid PDF file", 400

    input_path = os.path.join(UPLOAD_FOLDER, file.filename)
    output_filename = os.path.splitext(file.filename)[0] + '.docx'
    output_path = os.path.join(OUTPUT_FOLDER, output_filename)

    file.save(input_path)

    cv = Converter(input_path)
    cv.convert(output_path)
    cv.close()

    return send_file(output_path, as_attachment=True)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
