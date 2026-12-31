
from decimal import Decimal, InvalidOperation
from http import HTTPStatus

from flask import Blueprint, current_app, jsonify, request

from src.models.Payment import Payment
from src.models.Order import Order
from src.services.mercadopago import (
    get_order,
    verify_webhook_signature,
)
from src.utils import db


app = Blueprint('webhook', __name__, url_prefix='/webhook')


def _restore_order_stock(order):
    if order.status != 'pending':
        return False

    for item in order.items:
        item.product.stock += item.quantity

    order.status = 'cancelled'
    return True


@app.route('/mercadopago', methods=['POST'])
def mercadopago_webhook():
    secret = current_app.config.get(
        'MERCADO_PAGO_WEBHOOK_SECRET', ''
    )

    if not secret:
        current_app.logger.error(
            'Mercado Pago webhook secret is not configured'
        )
        return jsonify({
            'error': 'Webhook is not configured'
        }), HTTPStatus.SERVICE_UNAVAILABLE

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            'error': 'Invalid JSON body'
        }), HTTPStatus.BAD_REQUEST

    data_id = request.args.get('data.id')

    if not data_id and isinstance(data.get('data'), dict):
        data_id = data['data'].get('id')

    valid_signature = verify_webhook_signature(
        request.headers.get('x-signature'),
        request.headers.get('x-request-id'),
        data_id,
        secret,
    )

    if not valid_signature:
        return jsonify({
            'error': 'Invalid webhook signature'
        }), HTTPStatus.UNAUTHORIZED

    event_type = (
        request.args.get('type')
        or data.get('type')
        or data.get('topic')
    )

    if event_type not in {'order', 'orders_v2'}:
        return jsonify({
            'message': 'Notification ignored'
        }), HTTPStatus.OK

    try:
        gateway_order = get_order(data_id)

    except Exception:
        current_app.logger.exception(
            'Could not verify Mercado Pago order'
        )
        return jsonify({
            'error': 'Could not verify order'
        }), HTTPStatus.BAD_GATEWAY

    external_reference = gateway_order.get(
        'external_reference'
    )

    try:
        local_payment_id = int(external_reference)

    except (TypeError, ValueError):
        return jsonify({
            'error': 'Payment reference not found'
        }), HTTPStatus.NOT_FOUND

    payment = db.session.get(Payment, local_payment_id)

    if (
        payment is None
        or payment.provider != 'mercado_pago'
    ):
        return jsonify({
            'error': 'Payment not found'
        }), HTTPStatus.NOT_FOUND
    if (
        gateway_order.get('id') != str(data_id)
        or gateway_order.get('external_reference') != str(payment.id)
    ):
        return jsonify({
            'error': 'Mercado Pago order reference mismatch'
        }), HTTPStatus.CONFLICT

    if (
        payment.mercado_pago_order_id
        and payment.mercado_pago_order_id != str(data_id)
    ):
        return jsonify({
            'error': 'Mercado Pago order mismatch'
        }), HTTPStatus.CONFLICT

    order = db.session.get(Order, payment.order_id)

    if order is None:
        return jsonify({
            'error': 'Local order not found'
        }), HTTPStatus.NOT_FOUND

    try:
        gateway_amount = Decimal(
            str(gateway_order.get('total_amount'))
        )

    except (InvalidOperation, TypeError, ValueError):
        return jsonify({
            'error': 'Invalid amount from Mercado Pago'
        }), HTTPStatus.BAD_REQUEST

    if gateway_order.get('currency') != 'BRL':
        return jsonify({
            'error': 'Invalid payment currency'
        }), HTTPStatus.CONFLICT

    if gateway_amount != Decimal(payment.amount):
        current_app.logger.error(
            'Payment amount mismatch for payment %s',
            payment.id
        )
        return jsonify({
            'error': 'Payment amount mismatch'
        }), HTTPStatus.CONFLICT

    gateway_status = gateway_order.get('status')

    allowed_statuses = {
        'created',
        'processing',
        'processed',
        'action_required',
        'failed',
        'canceled',
        'expired',
        'refunded',
    }

    if not isinstance(gateway_status, str) or gateway_status not in allowed_statuses:
        return jsonify({
            'error': 'Invalid Mercado Pago order status'
        }), HTTPStatus.BAD_REQUEST

    transactions = gateway_order.get(
        'transactions', {}
    )

    gateway_payments = transactions.get(
        'payments', []
    ) if isinstance(transactions, dict) else []

    gateway_payment_id = None

    if gateway_payments:
        gateway_payment_id = gateway_payments[0].get('id')

    try:
        payment.mercado_pago_order_id = str(data_id)
        payment.payment_id = (
            str(gateway_payment_id)
            if gateway_payment_id
            else payment.payment_id
        )
        payment.status = gateway_status

        if gateway_status == 'processed':
            if order.status == 'pending':
                order.status = 'processing'

        elif gateway_status in {'failed', 'canceled', 'expired'}:
            _restore_order_stock(order)

        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            'Could not update payment and order from webhook'
        )
        return jsonify({
            'error': 'Could not update payment'
        }), HTTPStatus.INTERNAL_SERVER_ERROR

    return jsonify({
        'message': 'Payment notification processed'
    }), HTTPStatus.OK



