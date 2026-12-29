from http import HTTPStatus

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from src.models.User import User
from src.utils import db, requires_roles
from werkzeug.security import generate_password_hash
from src.models.Role import Role

app = Blueprint('user', __name__, url_prefix='/user')

def create_user():
    data = request.get_json()
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    role_id = data.get('role_id')

    if not name or not email or not password or not role_id:
        return jsonify({'error': 'Missing required fields'}), HTTPStatus.BAD_REQUEST

    # Check if the user already exists
    existing_user = db.session.query(User).filter_by(email=email).first()
    if existing_user:
        return jsonify({'error': 'User already exists'}), HTTPStatus.CONFLICT 

    role = db.session.get(Role, role_id)
    if role is None or role.name not in ('vendedor', 'cliente'):
        return jsonify({'error': 'Invalid role'}), HTTPStatus.BAD_REQUEST

    new_user = User(name=name, email=email, password=generate_password_hash(password), role=role)

    db.session.add(new_user)
    db.session.commit()

    return jsonify({'message': 'User created successfully', 'user_id': new_user.id}), HTTPStatus.CREATED

@app.route('/<int:user_id>', methods=['GET'])
@jwt_required()
@requires_roles('admin')
def get_user(user_id):
    user = db.session.query(User).get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    user_data = {
        'id': user.id,
        'name': user.name,
        'email': user.email
    }
    return jsonify(user_data), HTTPStatus.OK

@app.route('/register', methods=['POST'])
def register():
    return create_user()

@app.route('<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = db.session.query(User).get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': 'User deleted successfully'}), HTTPStatus.OK

@app.route('/<int:user_id>', methods=['PUT', 'PATCH'])
@jwt_required()
@requires_roles('admin')
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    data = request.get_json()
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')

    if name:
        user.name = name
    if email:
        user.email = email
    if password:
        user.password = generate_password_hash(password)

    db.session.commit()

    return jsonify({'message': 'User updated successfully'}), HTTPStatus.OK



