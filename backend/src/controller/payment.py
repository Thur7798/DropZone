
from decimal import Decimal
from http import HTTPStatus

from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from src.models.Order import Order
from src.models.Payment import Payment
from src.models.User import User
from src.services.mercadopago import MercadoPagoError, create_order
from src.utils import db, requires_roles


app = Blueprint('payment', __name__, url_prefix='/payment')


def _payment_to_dict(payment):
    return {
        'id': payment.id,
        'order_id': payment.order_id,
        'provider': payment.provider,
        'mercado_pago_order_id': payment.mercado_pago_order_id,
        'payment_id': payment.payment_id,
        'status': payment.status,
        'amount': float(payment.amount),
        'payment_url': payment.payment_url,
        'created_at': payment.created_at.isoformat(),
        'updated_at': payment.updated_at.isoformat(),
    }


def _can_view_payment(user, order):
    return (
        user.role.name == 'admin'
        or order.buyer_id == user.id
        or order.seller_id == user.id
    )


@app.route('/order/<int:order_id>', methods=['POST'])
@jwt_required()
@requires_roles('cliente')
def create_order_payment(order_id):
    user_id = int(get_jwt_identity())

    order = db.session.get(Order, order_id)

    if order is None or order.buyer_id != user_id:
        return jsonify({'error': 'Order not found'}), HTTPStatus.NOT_FOUND

    if order.status == 'cancelled':
        return jsonify({
            'error': 'Cannot pay for a cancelled order'
        }), HTTPStatus.CONFLICT

    existing_payment = Payment.query.filter_by(
        order_id=order.id
    ).order_by(Payment.created_at.desc()).first()

    if existing_payment:
        if existing_payment.status in {
            'created', 'processing', 'action_required', 'processed',
            'approved', 'authorized', 'in_process', 'refunded'
        } and existing_payment.mercado_pago_order_id and existing_payment.payment_url:
            return jsonify(_payment_to_dict(existing_payment)), HTTPStatus.OK

        if existing_payment.status == 'creating':
            return jsonify({
                'error': 'Payment checkout is already being created'
            }), HTTPStatus.CONFLICT

    amount = (
        Decimal(order.total_amount)
        + Decimal(order.shipping_cost)
    )

    payment = Payment(
        order_id=order.id,
        provider='mercado_pago',
        status='creating',
        amount=amount,
    )

    try:
        db.session.add(payment)
        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Could not create local payment record'
        )
        return jsonify({
            'error': 'Could not create payment'
        }), HTTPStatus.INTERNAL_SERVER_ERROR

    preference_items = [
        {
            'title': item.product.name,
            'quantity': item.quantity,
            'unit_price': format(
                Decimal(item.unit_price), '.2f'
            ),
        }
        for item in order.items
    ]

    if Decimal(order.shipping_cost) > 0:
        preference_items.append({
            'title': 'Frete',
            'quantity': 1,
            'unit_price': format(
                Decimal(order.shipping_cost), '.2f'
            ),
        })

    payload = {
        'type': 'online',
        'total_amount': format(amount, '.2f'),
        'external_reference': str(payment.id),
        'processing_mode': 'manual',
        'payer': {
            'email': order.buyer.email,
        },
        'items': preference_items,
    }

    try:
        mercado_pago_order = create_order(
            payload,
            idempotency_key=f'dropzone-payment-{payment.id}',
        )

        mercado_pago_order_id = mercado_pago_order.get('id')
        payment_url = mercado_pago_order.get('checkout_url')

        if not mercado_pago_order_id or not payment_url:
            raise MercadoPagoError(
                'Mercado Pago response is missing checkout details'
            )

        payment.mercado_pago_order_id = str(
            mercado_pago_order_id
        )
        payment.payment_url = payment_url
        payment.status = mercado_pago_order.get(
            'status', 'created'
        )

        db.session.commit()

    except MercadoPagoError as error:
        db.session.rollback()

        failed_payment = db.session.get(Payment, payment.id)

        if failed_payment is not None:
            failed_payment.status = 'failed'
            db.session.commit()

        return jsonify({
            'error': str(error)
        }), error.status_code

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Could not save Mercado Pago order'
        )

        failed_payment = db.session.get(Payment, payment.id)

        if failed_payment is not None:
            failed_payment.status = 'failed'
            db.session.commit()

        return jsonify({
            'error': 'Could not create payment checkout'
        }), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify(_payment_to_dict(payment)), HTTPStatus.CREATED


@app.route('/<int:payment_id>', methods=['GET'])
@jwt_required()
@requires_roles('cliente', 'vendedor', 'admin')
def get_payment(payment_id):
    user_id = int(get_jwt_identity())

    user = db.session.get(User, user_id)
    payment = db.session.get(Payment, payment_id)

    if payment is None:
        return jsonify({
            'error': 'Payment not found'
        }), HTTPStatus.NOT_FOUND

    order = db.session.get(Order, payment.order_id)

    if (
        user is None
        or order is None
        or not _can_view_payment(user, order)
    ):
        return jsonify({
            'error': 'Payment not found'
        }), HTTPStatus.NOT_FOUND

    return jsonify(_payment_to_dict(payment)), HTTPStatus.OK


@app.route('/order/<int:order_id>', methods=['GET'])
@jwt_required()
@requires_roles('cliente', 'vendedor', 'admin')
def get_order_payments(order_id):
    user_id = int(get_jwt_identity())

    user = db.session.get(User, user_id)
    order = db.session.get(Order, order_id)

    if (
        user is None
        or order is None
        or not _can_view_payment(user, order)
    ):
        return jsonify({
            'error': 'Order not found'
        }), HTTPStatus.NOT_FOUND

    payments = Payment.query.filter_by(
        order_id=order_id
    ).order_by(Payment.created_at.desc()).all()

    return jsonify([
        _payment_to_dict(payment)
        for payment in payments
    ]), HTTPStatus.OK

