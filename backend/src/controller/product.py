from http import HTTPStatus

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from src.utils import requires_roles, db
from src.models.File import File
from src.models.Product import Product

app = Blueprint('file', __name__, url_prefix = '/product')


from http import HTTPStatus
import os
import uuid
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename

from src.models.Product import Product
from src.models.File import File
from src.utils import db, requires_roles, allowed_file, allowed_file_size

app = Blueprint('product', __name__, url_prefix='/product')


@app.route('/', methods=['POST'])
@jwt_required()
@requires_roles('admin', 'vendedor')
def create_product():
    name = request.form.get('name')
    description = request.form.get('description')
    price = request.form.get('price')
    stock = request.form.get('stock')
    image = request.files.get('image')

    if not all([name, description, price, stock, image]):
        return jsonify({'error': 'Missing required fields'}), HTTPStatus.BAD_REQUEST

    name = name.strip()
    description = description.strip()

    if not name or not description:
        return jsonify({'error': 'Invalid product data'}), HTTPStatus.BAD_REQUEST

    try:
        price = Decimal(price)
        if not price.is_finite() or price < 0:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return jsonify({'error': 'Invalid product price'}), HTTPStatus.BAD_REQUEST

    try:
        stock = int(stock)
        if stock < 0:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid product stock'}), HTTPStatus.BAD_REQUEST

    if not image.filename:
        return jsonify({'error': 'Image filename is required'}), HTTPStatus.BAD_REQUEST

    if not allowed_file(image.filename):
        return jsonify({'error': 'Invalid image format'}), HTTPStatus.BAD_REQUEST

    if not allowed_file_size(image):
        return jsonify({'error': 'Image exceeds 50 MB'}), HTTPStatus.REQUEST_ENTITY_TOO_LARGE

    current_user_id = int(get_jwt_identity())

    filename = secure_filename(image.filename)
    stored_name = f"{uuid.uuid4().hex}_{filename}"

    upload_folder = current_app.config['UPLOAD_FOLDER']
    os.makedirs(upload_folder, exist_ok=True)

    file_path = os.path.join(upload_folder, stored_name)

    try:
        image.save(file_path)

        file_record = File(
            filename=filename,
            stored_name=stored_name,
            path=file_path,
            size=os.path.getsize(file_path),
            mime_type=image.mimetype or 'application/octet-stream',
            user_id=current_user_id
        )

        db.session.add(file_record)
        db.session.flush()

        product = Product(
            name=name,
            description=description,
            price=price,
            stock=stock,
            file_id=file_record.id,
            user_id=current_user_id
        )

        db.session.add(product)
        db.session.commit()

    except Exception:
        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        current_app.logger.exception("Error creating product")
        return jsonify({'error': 'Product creation failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Product created successfully',
        'product_id': product.id,
        'image_id': file_record.id
    }), HTTPStatus.CREATED

@app.route('/', methods=['GET'])
@jwt_required()
@requires_roles('admin', 'vendedor', 'cliente')
def get_products():
    current_user_id = int(get_jwt_identity())

    products = Product.query.filter_by(
        user_id=current_user_id
    ).order_by(Product.created_at.desc()).all()

    return jsonify([
        {
            'id': product.id,
            'name': product.name,
            'description': product.description,
            'price': float(product.price),
            'stock': product.stock,
            'created_at': product.created_at.isoformat(),
            'updated_at': product.updated_at.isoformat(),
            'image': {
                'id': product.image.id,
                'filename': product.image.filename,
                'mime_type': product.image.mime_type
            }
        }
        for product in products
    ]), HTTPStatus.OK

@app.route('/<int:product_id>', methods=['GET'])
@jwt_required()
@requires_roles('admin', 'vendedor', 'cliente')
def get_product(product_id):
    current_user_id = int(get_jwt_identity())

    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({'error': 'Product not found'}), HTTPStatus.NOT_FOUND

    if product.user_id != current_user_id:
        return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    return jsonify({
        'id': product.id,
        'name': product.name,
        'description': product.description,
        'price': float(product.price),
        'stock': product.stock,
        'created_at': product.created_at.isoformat(),
        'updated_at': product.updated_at.isoformat(),
        'image': {
            'id': product.image.id,
            'filename': product.image.filename,
            'mime_type': product.image.mime_type
        }
    }), HTTPStatus.OK


@app.route('/<int:product_id>', methods=['PUT'])
@jwt_required()
@requires_roles('admin', 'vendedor')
def update_product(product_id):
    current_user_id = int(get_jwt_identity())

    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({'error': 'Product not found'}), HTTPStatus.NOT_FOUND

    if product.user_id != current_user_id:
        return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    name = request.form.get('name')
    description = request.form.get('description')
    price = request.form.get('price')
    stock = request.form.get('stock')
    image = request.files.get('image')

    if name is not None:
        if not name.strip():
            return jsonify({'error': 'Invalid product name'}), HTTPStatus.BAD_REQUEST
        product.name = name.strip()

    if description is not None:
        if not description.strip():
            return jsonify({'error': 'Invalid product description'}), HTTPStatus.BAD_REQUEST
        product.description = description.strip()

    if price is not None:
        try:
            price_value = Decimal(price)
            if not price_value.is_finite() or price_value < 0:
                raise InvalidOperation
            product.price = price_value
        except (InvalidOperation, ValueError):
            return jsonify({'error': 'Invalid product price'}), HTTPStatus.BAD_REQUEST

    if stock is not None:
        try:
            stock_value = int(stock)
            if stock_value < 0:
                raise ValueError
            product.stock = stock_value
        except (ValueError, TypeError):
            return jsonify({'error': 'Invalid product stock'}), HTTPStatus.BAD_REQUEST

    new_file_path = None
    old_file = None

    if image and image.filename:
        if not allowed_file(image.filename):
            return jsonify({'error': 'Invalid image format'}), HTTPStatus.BAD_REQUEST

        if not allowed_file_size(image):
            return jsonify({'error': 'Image exceeds 50 MB'}), HTTPStatus.REQUEST_ENTITY_TOO_LARGE

        filename = secure_filename(image.filename)
        stored_name = f"{uuid.uuid4().hex}_{filename}"

        upload_folder = current_app.config['UPLOAD_FOLDER']
        os.makedirs(upload_folder, exist_ok=True)

        new_file_path = os.path.join(upload_folder, stored_name)

        old_file = product.image

    try:
        if new_file_path:
            image.save(new_file_path)

            new_file = File(
                filename=filename,
                stored_name=stored_name,
                path=new_file_path,
                size=os.path.getsize(new_file_path),
                mime_type=image.mimetype or 'application/octet-stream',
                user_id=current_user_id
            )

            db.session.add(new_file)
            db.session.flush()

            product.file_id = new_file.id

        db.session.commit()

        if old_file and old_file.path != new_file_path:
            old_path = old_file.path
            db.session.delete(old_file)
            db.session.commit()

            if os.path.exists(old_path):
                os.remove(old_path)

    except Exception:
        db.session.rollback()

        if new_file_path and os.path.exists(new_file_path):
            os.remove(new_file_path)

        current_app.logger.exception("Error updating product")
        return jsonify({'error': 'Product update failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Product updated successfully',
        'product_id': product.id
    }), HTTPStatus.OK

@app.route('/<int:product_id>', methods=['DELETE'])
@jwt_required()
@requires_roles('admin', 'vendedor')
def delete_product(product_id):
    current_user_id = int(get_jwt_identity())
    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({'error': 'Product not found'}), HTTPStatus.NOT_FOUND

    if product.user_id != current_user_id:
        return jsonify({'error': 'Access denied'}), HTTPStatus.FORBIDDEN

    image = product.image
    image_path = image.path if image else None

    try:
        db.session.delete(product)
        if image is not None:
            db.session.delete(image)
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Error deleting product')
        return jsonify({'error': 'Product deletion failed'}), HTTPStatus.INTERNAL_SERVER_ERROR

    if image_path and os.path.exists(image_path):
        try:
            os.remove(image_path)
        except OSError:
            current_app.logger.exception('Product was deleted, but its image file could not be removed')

    return jsonify({'message': 'Product deleted successfully'}), HTTPStatus.OK


@app.route('/catalog', methods=['GET'])
@jwt_required()
@requires_roles('admin', 'vendedor', 'cliente')
def get_catalog():
    products = Product.query.order_by(
        Product.created_at.desc()
    ).all()

    return jsonify([
        {
            'id': product.id,
            'name': product.name,
            'description': product.description,
            'price': float(product.price),
            'stock': product.stock,
            'seller': {
                'id': product.user.id,
                'name': product.user.name
            },
            'image': {
                'id': product.image.id,
                'filename': product.image.filename,
                'mime_type': product.image.mime_type
            }
        }
        for product in products
    ]), HTTPStatus.OK
