_BRAZILIAN_STATES = {
    'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT',
    'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO',
    'RR', 'SC', 'SP', 'SE', 'TO',
}
_ADDRESS_FIELDS = ('zip_code', 'street', 'number', 'complement', 'neighborhood', 'city', 'state')
_REQUIRED_ADDRESS_FIELDS = ('zip_code', 'street', 'number', 'neighborhood', 'city', 'state')
_ADDRESS_FIELD_LIMITS = {
    'zip_code': 9,
    'street': 150,
    'number': 10,
    'complement': 100,
    'neighborhood': 100,
    'city': 100,
    'state': 2,
}


def validate_address_data(data, partial=False):
    if not isinstance(data, dict):
        return None, 'Invalid address JSON'

    if not partial:
        missing = [field for field in _REQUIRED_ADDRESS_FIELDS if field not in data]
        if missing:
            return None, 'Missing required address fields: ' + ', '.join(missing)

    values = {}
    for field in _ADDRESS_FIELDS:
        if field not in data:
            continue

        value = data[field]
        if field == 'complement' and value is None:
            values[field] = None
            continue

        if not isinstance(value, str):
            return None, f'Invalid address field: {field}'

        value = value.strip()
        if field == 'state':
            value = value.upper()
        if field != 'complement' and not value:
            return None, f'Invalid address field: {field}'
        if len(value) > _ADDRESS_FIELD_LIMITS[field]:
            return None, f'{field} exceeds {_ADDRESS_FIELD_LIMITS[field]} characters'
        if field == 'zip_code':
            if len(value) != 9 or value[5] != '-' or not value[:5].isdigit() or not value[6:].isdigit():
                return None, 'zip_code must use the format 00000-000'
        if field == 'state' and value not in _BRAZILIAN_STATES:
            return None, 'Invalid Brazilian state abbreviation'

        values[field] = value or None

    return values, None
