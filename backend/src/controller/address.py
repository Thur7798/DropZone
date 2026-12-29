from http import HTTPStatus

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from src.models.Address import Address
from src.utils import db
from src.validators import validate_address_data


app = Blueprint('address', __name__, url_prefix='/address')

def _serialize_address(address):
    return {
        'id': address.id,
        'zip_code': address.zip_code,
        'street': address.street,
        'number': address.number,
        'complement': address.complement,
        'neighborhood': address.neighborhood,
        'city': address.city,
        'state': address.state,
        'user_id': address.user_id,
    }


@app.route('/', methods=['POST'])
@jwt_required()
def create_address():
    data = request.get_json(silent=True)
    values, error = validate_address_data(data)
    if error:
        return jsonify({'error': error}), HTTPStatus.BAD_REQUEST

    address = Address(**values, user_id=int(get_jwt_identity()))
    try:
        db.session.add(address)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Address creation failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Address created successfully',
        'address': _serialize_address(address),
    }), HTTPStatus.CREATED


@app.route('/', methods=['GET'])
@jwt_required()
def get_addresses():
    user_id = int(get_jwt_identity())
    addresses = Address.query.filter_by(user_id=user_id).order_by(Address.id.asc()).all()
    return jsonify([_serialize_address(address) for address in addresses]), HTTPStatus.OK


@app.route('/<int:address_id>', methods=['GET'])
@jwt_required()
def get_address(address_id):
    user_id = int(get_jwt_identity())
    address = db.session.get(Address, address_id)
    if address is None or address.user_id != user_id:
        return jsonify({'error': 'Address not found'}), HTTPStatus.NOT_FOUND

    return jsonify(_serialize_address(address)), HTTPStatus.OK


@app.route('/<int:address_id>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_address(address_id):
    user_id = int(get_jwt_identity())
    address = db.session.get(Address, address_id)
    if address is None or address.user_id != user_id:
        return jsonify({'error': 'Address not found'}), HTTPStatus.NOT_FOUND

    data = request.get_json(silent=True)
    values, error = validate_address_data(data, partial=True)
    if error:
        return jsonify({'error': error}), HTTPStatus.BAD_REQUEST
    if not values:
        return jsonify({'error': 'No address fields provided'}), HTTPStatus.BAD_REQUEST

    for field, value in values.items():
        setattr(address, field, value)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Address update failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Address updated successfully',
        'address': _serialize_address(address),
    }), HTTPStatus.OK


@app.route('/<int:address_id>', methods=['DELETE'])
@jwt_required()
def delete_address(address_id):
    user_id = int(get_jwt_identity())
    address = db.session.get(Address, address_id)
    if address is None or address.user_id != user_id:
        return jsonify({'error': 'Address not found'}), HTTPStatus.NOT_FOUND

    try:
        db.session.delete(address)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Address deletion failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({'message': 'Address deleted successfully'}), HTTPStatus.OK


