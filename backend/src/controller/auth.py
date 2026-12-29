from http import HTTPStatus
from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash
from src.models.User import User
from src.utils import db

app = Blueprint('auth', __name__, url_prefix='/auth')

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({'error': 'Missing required fields'}), HTTPStatus.BAD_REQUEST

    user = db.session.query(User).filter_by(email=email).first()
    if not user or not check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid email or password'}), HTTPStatus.UNAUTHORIZED

    token = create_access_token(identity=str(user.id))
    return jsonify({'access_token': token}), HTTPStatus.OK