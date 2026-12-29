from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from src.models.Role import Role
from src.utils import db, requires_roles
from http import HTTPStatus

app = Blueprint('role', __name__, url_prefix='/roles')

@app.route('/', methods=['POST'])
@jwt_required()
@requires_roles('admin')
def handle_roles():
    data = request.json
    role_name = data.get('name')
    if not role_name:
        return {'message': 'Role name is required'}, HTTPStatus.BAD_REQUEST
    else:
        role = Role(name=role_name)
        db.session.add(role)
        db.session.commit()
        return {'message': 'Role created successfully'}, HTTPStatus.CREATED