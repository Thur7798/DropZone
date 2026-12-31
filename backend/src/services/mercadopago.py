
import hashlib
import hmac
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen



class MercadoPagoError(Exception):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


def _request(method, path, payload=None, idempotency_key=None):
    access_token = os.getenv('MERCADO_PAGO_ACCESS_TOKEN', '').strip()

    if not access_token:
        raise MercadoPagoError(
            'Mercado Pago access token is not configured', 503
        )

    body = None if payload is None else json.dumps(payload).encode('utf-8')

    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json',
    }

    if body is not None:
        headers['Content-Type'] = 'application/json'

    if idempotency_key:
        headers['X-Idempotency-Key'] = idempotency_key

    api_base_url = os.getenv(
        'MERCADO_PAGO_API_BASE_URL',
        'https://api.mercadopago.com'
    ).rstrip('/')

    request = Request(
        f'{api_base_url}{path}',
        data=body,
        headers=headers,
        method=method
    )

    try:
        with urlopen(request, timeout=20) as response:
            response_body = response.read()

    except HTTPError as error:
        try:
            details = json.loads(error.read().decode('utf-8'))
            message = details.get(
                'message',
                'Mercado Pago rejected the request'
            )
        except (ValueError, UnicodeDecodeError):
            message = 'Mercado Pago rejected the request'

        raise MercadoPagoError(message, 502) from error

    except (URLError, TimeoutError) as error:
        raise MercadoPagoError(
            'Could not connect to Mercado Pago', 502
        ) from error

    try:
        return json.loads(response_body.decode('utf-8'))

    except (ValueError, UnicodeDecodeError) as error:
        raise MercadoPagoError(
            'Mercado Pago returned an invalid response', 502
        ) from error


def create_order(payload, idempotency_key):
    return _request(
        'POST',
        '/v1/orders',
        payload,
        idempotency_key
    )


def get_order(order_id):
    safe_order_id = quote(str(order_id), safe='')
    return _request('GET', f'/v1/orders/{safe_order_id}')


def verify_webhook_signature(
    x_signature,
    x_request_id,
    data_id,
    secret
):
    if not all((x_signature, x_request_id, data_id, secret)):
        return False

    parts = {}

    for segment in x_signature.split(','):
        key, separator, value = segment.strip().partition('=')

        if separator:
            parts[key] = value

    timestamp = parts.get('ts')
    received_signature = parts.get('v1')

    if not timestamp or not received_signature:
        return False

    manifest = (
        f'id:{str(data_id).lower()};'
        f'request-id:{x_request_id};'
        f'ts:{timestamp};'
    )

    expected_signature = hmac.new(
        secret.encode('utf-8'),
        manifest.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        received_signature
    )
