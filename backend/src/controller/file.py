from http import HTTPStatus
import os
import uuid

from flask import Blueprint, jsonify, request, current_app, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from src.utils import allowed_file_size, requires_roles, db, allowed_file, secure_filename
from src.models.File import File


app = Blueprint('file', __name__, url_prefix='/file')

@app.route('/upload', methods=['POST'])
@jwt_required()
@requires_roles('admin', 'vendedor')
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part in the request'}), HTTPStatus.BAD_REQUEST

    file = request.files['file']

    if file.filename == '':
        return jsonify({'error': 'No selected file'}), HTTPStatus.BAD_REQUEST

    if not allowed_file_size(file):
        return jsonify({'error': 'File size exceeds the maximum limit of 50 MB'}), HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        stored_name = f"{uuid.uuid4().hex}_{filename}"
        upload_folder = current_app.config['UPLOAD_FOLDER']
        os.makedirs(upload_folder, exist_ok=True)

        file_path = os.path.join(upload_folder, stored_name)

        try:
            file.save(file_path)
            file_size = os.path.getsize(file_path)
            mime_type = file.mimetype
            current_user_id = get_jwt_identity()

            new_file = File(
                filename=filename,
                stored_name=stored_name,
                path=file_path,
                size=file_size,
                mime_type=mime_type,
                user_id=current_user_id
            )

            db.session.add(new_file)
            db.session.commit()

            return jsonify({
                'message': 'File uploaded successfully',
                'file_id': new_file.id
            }), HTTPStatus.CREATED

        except Exception:
            db.session.rollback()

            if os.path.exists(file_path):
                os.remove(file_path)

            current_app.logger.exception("Error uploading file")

            return jsonify({
                'error': 'An internal error occurred while uploading the file'
            }), HTTPStatus.INTERNAL_SERVER_ERROR

    else:
        return jsonify({'error': 'Invalid file type'}), HTTPStatus.BAD_REQUEST

@app.route('/files', methods=['GET'])
@jwt_required()
@requires_roles('admin', 'vendedor', 'cliente')
def get_files():
    current_user_id = get_jwt_identity()
    files = File.query.filter_by(user_id=current_user_id).order_by(File.uploaded_at.desc()).all()

    return jsonify([{
        'id': file.id,
        'filename': file.filename,
        'size': file.size,
        'mime_type': file.mime_type,
        'uploaded_at': file.uploaded_at.isoformat()
    } for file in files]), HTTPStatus.OK

@app.route('/<int:file_id>', methods=['GET'])
@jwt_required()
@requires_roles('admin', 'vendedor', 'cliente')
def get_file(file_id):
    current_user_id = int(get_jwt_identity())

    file = File.query.get(file_id)

    if not file:
        return jsonify({'error': 'File not found'}), HTTPStatus.NOT_FOUND

    if file.user_id != current_user_id:
        return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    if not os.path.exists(file.path):
        return jsonify({'error': 'Physical file not found'}), HTTPStatus.NOT_FOUND

    return send_file(
        file.path,
        mimetype=file.mime_type,
        as_attachment=False,
        download_name=file.filename
    )

@app.route('/<int:file_id>', methods=['DELETE'])
@jwt_required()
@requires_roles('admin', 'vendedor')
def delete_file(file_id):
    current_user_id = int(get_jwt_identity())

    file = File.query.get(file_id)

    if not file:
        return jsonify({'error': 'File not found'}), HTTPStatus.NOT_FOUND

    if file.user_id != current_user_id:
        return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    try:
        if os.path.exists(file.path):
            os.remove(file.path)

        db.session.delete(file)
        db.session.commit()

        return jsonify({
            'message': 'File deleted successfully'
        }), HTTPStatus.OK

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Error deleting file")

        return jsonify({
            'error': 'An internal error occurred while deleting the file'
        }), HTTPStatus.INTERNAL_SERVER_ERROR