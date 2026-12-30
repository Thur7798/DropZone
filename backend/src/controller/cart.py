
from http import HTTPStatus

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from src.models.Cart import Cart
from src.models.CartItem import CartItem
from src.models.Product import Product
from src.utils import db, requires_roles


app = Blueprint('cart', __name__, url_prefix='/cart')


@app.route('/items', methods=['POST'])
@jwt_required()
@requires_roles('cliente')
def add_item():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body'}), HTTPStatus.BAD_REQUEST

    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)

    if (
        isinstance(product_id, bool) or not isinstance(product_id, int)
        or isinstance(quantity, bool) or not isinstance(quantity, int)
        or quantity <= 0
    ):
        return jsonify({'error': 'Invalid product_id or quantity'}), HTTPStatus.BAD_REQUEST

    user_id = int(get_jwt_identity())

    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({'error': 'Product not found'}), HTTPStatus.NOT_FOUND

    if product.user_id == user_id:
        return jsonify({
            'error': 'You cannot add your own product'
        }), HTTPStatus.BAD_REQUEST

    if product.stock < quantity:
        return jsonify({
            'error': 'Insufficient stock'
        }), HTTPStatus.BAD_REQUEST

    cart = Cart.query.filter_by(user_id=user_id).first()

    if cart is None:
        cart = Cart(user_id=user_id)
        db.session.add(cart)
        db.session.flush()

    cart_item = CartItem.query.filter_by(
        cart_id=cart.id,
        product_id=product_id
    ).first()

    if cart_item:
        new_quantity = cart_item.quantity + quantity

        if new_quantity > product.stock:
            return jsonify({
                'error': 'Insufficient stock for requested quantity'
            }), HTTPStatus.BAD_REQUEST

        cart_item.quantity = new_quantity
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            product_id=product_id,
            quantity=quantity
        )
        db.session.add(cart_item)

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            'error': 'Failed to add product to cart'
        }), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Product added to cart successfully',
        'cart_item_id': cart_item.id,
        'product_id': product_id,
        'quantity': cart_item.quantity
    }), HTTPStatus.CREATED

@app.route('/', methods=['GET'])
@jwt_required()
@requires_roles('cliente')
def get_cart():
    user_id = int(get_jwt_identity())

    cart = Cart.query.filter_by(user_id=user_id).first()

    if cart is None:
        return jsonify({
            'items': [],
            'total': 0.0
        }), HTTPStatus.OK

    total = 0
    items = []

    for item in cart.items:
        product = item.product
        subtotal = product.price * item.quantity
        total += subtotal

        items.append({
            'id': item.id,
            'product_id': product.id,
            'name': product.name,
            'description': product.description,
            'unit_price': float(product.price),
            'quantity': item.quantity,
            'subtotal': float(subtotal),
            'stock': product.stock,
            'seller_id': product.user_id,
            'image_id': product.file_id
        })

    return jsonify({
        'cart_id': cart.id,
        'items': items,
        'total': float(total)
    }), HTTPStatus.OK


@app.route('/items/<int:item_id>', methods=['PUT', 'PATCH'])
@jwt_required()
@requires_roles('cliente')
def update_cart_item(item_id):
    user_id = int(get_jwt_identity())

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body'}), HTTPStatus.BAD_REQUEST

    quantity = data.get('quantity')

    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        return jsonify({'error': 'Invalid quantity'}), HTTPStatus.BAD_REQUEST

    cart = Cart.query.filter_by(user_id=user_id).first()

    if cart is None:
        return jsonify({'error': 'Cart not found'}), HTTPStatus.NOT_FOUND

    cart_item = CartItem.query.filter_by(
        id=item_id,
        cart_id=cart.id
    ).first()

    if cart_item is None:
        return jsonify({'error': 'Cart item not found'}), HTTPStatus.NOT_FOUND

    product = db.session.get(Product, cart_item.product_id)

    if product is None:
        return jsonify({'error': 'Product not found'}), HTTPStatus.NOT_FOUND

    if quantity > product.stock:
        return jsonify({'error': 'Insufficient stock'}), HTTPStatus.BAD_REQUEST

    cart_item.quantity = quantity

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'error': 'Failed to update cart item'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Cart item updated successfully',
        'item_id': cart_item.id,
        'quantity': cart_item.quantity
    }), HTTPStatus.OK

@app.route('/items/<int:item_id>', methods=['DELETE'])
@jwt_required()
@requires_roles('cliente')
def remove_cart_item(item_id):
    user_id = int(get_jwt_identity())

    cart = Cart.query.filter_by(user_id=user_id).first()

    if cart is None:
        return jsonify({'error': 'Cart not found'}), HTTPStatus.NOT_FOUND

    cart_item = CartItem.query.filter_by(
        id=item_id,
        cart_id=cart.id
    ).first()

    if cart_item is None:
        return jsonify({'error': 'Cart item not found'}), HTTPStatus.NOT_FOUND

    try:
        db.session.delete(cart_item)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({
            'error': 'Failed to remove cart item'
        }), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Product removed from cart successfully'
    }), HTTPStatus.OK