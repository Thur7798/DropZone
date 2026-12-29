from decimal import Decimal
from http import HTTPStatus

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import or_, update

from src.models.Address import Address
from src.models.Order import Order
from src.models.OrderItem import OrderItem
from src.models.Product import Product
from src.models.User import User
from src.utils import db, requires_roles


app = Blueprint('order', __name__, url_prefix='/order')


class InsufficientStockError(Exception):
    pass


def _order_to_dict(order, include_address=False):
    result = {
        'id': order.id,
        'buyer_id': order.buyer_id,
        'seller_id': order.seller_id,
        'status': order.status,
        'total_amount': float(order.total_amount),
        'shipping_cost': float(order.shipping_cost),
        'tracking_code': order.tracking_code,
        'created_at': order.created_at.isoformat(),
        'updated_at': order.updated_at.isoformat(),
        'items': [
            {
                'product_id': item.product_id,
                'quantity': item.quantity,
                'unit_price': float(item.unit_price),
                'subtotal': float(item.subtotal),
            }
            for item in order.items
        ],
    }
    if include_address:
        result['shipping_address'] = {
            'zip_code': order.zip_code,
            'street': order.street,
            'number': order.number,
            'complement': order.complement,
            'neighborhood': order.neighborhood,
            'city': order.city,
            'state': order.state,
        }
    return result


@app.route('/', methods=['POST'])
@jwt_required()
@requires_roles('cliente')
def create_order():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body'}), HTTPStatus.BAD_REQUEST

    address_id = data.get('address_id')
    items = data.get('items')
    if isinstance(address_id, bool) or not isinstance(address_id, int):
        return jsonify({'error': 'Invalid address_id'}), HTTPStatus.BAD_REQUEST
    if not isinstance(items, list) or not items:
        return jsonify({'error': 'Items must be a non-empty list'}), HTTPStatus.BAD_REQUEST

    buyer_id = int(get_jwt_identity())
    address = Address.query.filter_by(id=address_id, user_id=buyer_id).first()
    if address is None:
        return jsonify({'error': 'Address not found'}), HTTPStatus.NOT_FOUND

    quantities = {}
    for item in items:
        if not isinstance(item, dict):
            return jsonify({'error': 'Invalid item'}), HTTPStatus.BAD_REQUEST

        product_id = item.get('product_id')
        quantity = item.get('quantity')
        if (
            isinstance(product_id, bool) or not isinstance(product_id, int)
            or isinstance(quantity, bool) or not isinstance(quantity, int)
            or quantity <= 0
        ):
            return jsonify({'error': 'Invalid product_id or quantity'}), HTTPStatus.BAD_REQUEST
        quantities[product_id] = quantities.get(product_id, 0) + quantity

    products = []
    seller_id = None
    for product_id, quantity in quantities.items():
        product = db.session.get(Product, product_id)
        if product is None:
            return jsonify({'error': f'Product {product_id} not found'}), HTTPStatus.NOT_FOUND
        if product.user_id == buyer_id:
            return jsonify({'error': 'You cannot buy your own product'}), HTTPStatus.BAD_REQUEST
        if seller_id is None:
            seller_id = product.user_id
        elif seller_id != product.user_id:
            return jsonify({'error': 'All products must belong to the same seller'}), HTTPStatus.BAD_REQUEST
        if product.stock < quantity:
            return jsonify({
                'error': f'Insufficient stock for product {product.id}'
            }), HTTPStatus.CONFLICT
        products.append((product, quantity))

    total = Decimal('0.00')
    order_items = []
    for product, quantity in products:
        unit_price = Decimal(str(product.price))
        subtotal = unit_price * quantity
        total += subtotal
        order_items.append(OrderItem(
            product_id=product.id,
            quantity=quantity,
            unit_price=unit_price,
            subtotal=subtotal,
        ))

    order = Order(
        buyer_id=buyer_id,
        seller_id=seller_id,
        status='pending',
        total_amount=total,
        shipping_cost=Decimal('0.00'),
        zip_code=address.zip_code,
        street=address.street,
        number=address.number,
        complement=address.complement,
        neighborhood=address.neighborhood,
        city=address.city,
        state=address.state,
        items=order_items,
    )

    try:
        for product, quantity in products:
            result = db.session.execute(
                update(Product)
                .where(Product.id == product.id, Product.stock >= quantity)
                .values(stock=Product.stock - quantity)
            )
            if result.rowcount != 1:
                raise InsufficientStockError

        db.session.add(order)
        db.session.commit()
    except InsufficientStockError:
        db.session.rollback()
        return jsonify({'error': 'Product stock changed; please retry'}), HTTPStatus.CONFLICT
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Failed to create order')
        return jsonify({'error': 'Failed to create order'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Order created successfully',
        'order_id': order.id,
        'status': order.status,
        'total_amount': float(order.total_amount),
        'shipping_cost': float(order.shipping_cost),
        'items': [
            {
                'product_id': item.product_id,
                'quantity': item.quantity,
                'unit_price': float(item.unit_price),
                'subtotal': float(item.subtotal),
            }
            for item in order.items
        ],
    }), HTTPStatus.CREATED


@app.route('/', methods=['GET'])
@jwt_required()
@requires_roles('cliente', 'vendedor', 'admin')
def get_orders():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if user is None:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    query = Order.query
    if user.role.name != 'admin':
        query = query.filter(or_(
            Order.buyer_id == user_id,
            Order.seller_id == user_id,
        ))

    orders = query.order_by(Order.created_at.desc()).all()
    return jsonify([_order_to_dict(order) for order in orders]), HTTPStatus.OK


@app.route('/<int:order_id>', methods=['GET'])
@jwt_required()
@requires_roles('cliente', 'vendedor', 'admin')
def get_order(order_id):
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    order = db.session.get(Order, order_id)

    if order is None:
        return jsonify({'error': 'Order not found'}), HTTPStatus.NOT_FOUND
    if user is None:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND
    if user.role.name != 'admin' and order.buyer_id != user_id and order.seller_id != user_id:
        return jsonify({'error': 'Order not found'}), HTTPStatus.NOT_FOUND

    return jsonify(_order_to_dict(order, include_address=True)), HTTPStatus.OK


@app.route('/<int:order_id>/status', methods=['PATCH'])
@jwt_required()
@requires_roles('vendedor', 'admin')
def update_order_status(order_id):
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    order = db.session.get(Order, order_id)

    if order is None:
        return jsonify({'error': 'Order not found'}), HTTPStatus.NOT_FOUND
    if user is None:
        return jsonify({'error': 'User not found'}), HTTPStatus.NOT_FOUND

    is_admin = user.role.name == 'admin'
    if order.seller_id != user_id and not is_admin:
        return jsonify({'error': 'Order not found'}), HTTPStatus.NOT_FOUND

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Invalid JSON body'}), HTTPStatus.BAD_REQUEST

    status = data.get('status')
    allowed_statuses = {'processing', 'shipped', 'delivered', 'cancelled'}
    if not isinstance(status, str) or status not in allowed_statuses:
        return jsonify({'error': 'Invalid order status'}), HTTPStatus.BAD_REQUEST

    if status == order.status:
        return jsonify({
            'message': 'Order status unchanged',
            'order_id': order.id,
            'status': order.status,
        }), HTTPStatus.OK

    valid_transitions = {
        'pending': {'processing', 'cancelled'},
        'processing': {'shipped', 'cancelled'},
        'shipped': {'delivered'},
        'delivered': set(),
        'cancelled': set(),
    }
    if status not in valid_transitions.get(order.status, set()):
        return jsonify({'error': 'Invalid order status transition'}), HTTPStatus.CONFLICT

    try:
        if status == 'cancelled' and order.status != 'cancelled':
            for item in order.items:
                product = db.session.get(Product, item.product_id)
                if product is not None:
                    product.stock += item.quantity

        order.status = status
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.exception('Failed to update order status')
        return jsonify({'error': 'Failed to update order'}), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Order status updated successfully',
        'order_id': order.id,
        'status': order.status,
    }), HTTPStatus.OK

