from http import HTTPStatus

from flask import Blueprint, request, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from src.models.User import User
from src.models.Address import Address
from src.utils import db, requires_roles, is_valid_email
from src.validators import validate_address_data
from werkzeug.security import generate_password_hash
from src.models.Role import Role

app = Blueprint('user', __name__, url_prefix='/user')

def create_user():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON'}), HTTPStatus.BAD_REQUEST

    name = data.get('name')
    email = data.get('email')
    password = data.get('password')
    role_id = data.get('role_id')
    address_data = data.get('address')

    if not all([name, email, password, role_id]) or address_data is None:
        return jsonify({'error': 'Missing required fields'}), HTTPStatus.BAD_REQUEST

    if not isinstance(name, str) or not isinstance(email, str) or not isinstance(password, str):
        return jsonify({'error': 'Invalid field types'}), HTTPStatus.BAD_REQUEST

    name = name.strip()
    email = email.strip().lower()

    if not name or not email or len(password) < 8:
        return jsonify({'error': 'Invalid name, email or password'}), HTTPStatus.BAD_REQUEST

    if not is_valid_email(email):
        return jsonify({'error': 'Invalid email format'}), HTTPStatus.BAD_REQUEST

    existing_user = db.session.query(User).filter_by(email=email).first()

    if existing_user:
        return jsonify({'error': 'User already exists'}), HTTPStatus.CONFLICT

    address_values, address_error = validate_address_data(address_data)
    if address_error:
        return jsonify({'error': address_error}), HTTPStatus.BAD_REQUEST

    role = db.session.get(Role, role_id)

    if role is None or role.name not in ('vendedor', 'cliente'):
        return jsonify({'error': 'Invalid role'}), HTTPStatus.BAD_REQUEST

    new_user = User(
        name=name,
        email=email,
        password=generate_password_hash(password),
        role=role
    )
    new_user.addresses.append(Address(**address_values))

    try:
        db.session.add(new_user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Database operation failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'User created successfully',
        'user_id': new_user.id
    }), HTTPStatus.CREATED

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

@app.route('/<int:user_id>', methods=['DELETE'])
@jwt_required()
def delete_user(user_id):
    current_user_id = get_jwt_identity()
    current_user = db.session.get(User, current_user_id)

    if int(current_user_id) != user_id:
        if not current_user or current_user.role.name != 'admin':
            return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    db.session.delete(user)
    db.session.commit()

    return jsonify({'message': 'User deleted successfully'}), HTTPStatus.OK

@app.route('/<int:user_id>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_user(user_id):
    current_user_id = get_jwt_identity()
    current_user = db.session.get(User, current_user_id)

    if int(current_user_id) != user_id:
        if not current_user or current_user.role.name != 'admin':
            return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    user = db.session.get(User, user_id)

    if not user:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON'}), HTTPStatus.BAD_REQUEST

    name = data.get('name')
    email = data.get('email')
    password = data.get('password')

    if name is not None:
        if not isinstance(name, str) or not name.strip():
            return jsonify({'error': 'Invalid name'}), HTTPStatus.BAD_REQUEST

        user.name = name.strip()

    if email is not None:
        if not isinstance(email, str) or not email.strip():
            return jsonify({'error': 'Invalid email'}), HTTPStatus.BAD_REQUEST

        email = email.strip().lower()

        if not is_valid_email(email):
            return jsonify({'error': 'Invalid email format'}), HTTPStatus.BAD_REQUEST

        existing_user = db.session.query(User).filter(
            User.email == email,
            User.id != user_id
        ).first()

        if existing_user:
            return jsonify({'error': 'Email already in use'}), HTTPStatus.CONFLICT

        user.email = email

    if password is not None:
        if not isinstance(password, str) or len(password) < 8:
            return jsonify({'error': 'Password must have at least 8 characters'}), HTTPStatus.BAD_REQUEST

        user.password = generate_password_hash(password)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Database operation failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({'message': 'User updated successfully'}), HTTPStatus.OK






