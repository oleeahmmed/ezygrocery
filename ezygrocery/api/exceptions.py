from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework import status


class APIError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = 'error'

    def __init__(self, message, code=None, status_code=None):
        self.detail = message
        if code:
            self.default_code = code
        if status_code:
            self.status_code = status_code


def success_response(data=None, message=None, meta=None, status_code=status.HTTP_200_OK):
    payload = {'success': True, 'data': data}
    if message:
        payload['message'] = message
    if meta is not None:
        payload['meta'] = meta
    return Response(payload, status=status_code)


def error_response(message, code='error', status_code=status.HTTP_400_BAD_REQUEST, details=None):
    error = {'code': code, 'message': message}
    if details is not None:
        error['details'] = details
    return Response({'success': False, 'error': error}, status=status_code)


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is not None:
        message = response.data
        if isinstance(message, dict):
            if 'detail' in message:
                message = str(message['detail'])
            else:
                message = str(message)
        elif isinstance(message, list):
            message = '; '.join(str(item) for item in message)
        return error_response(str(message), code='api_error', status_code=response.status_code)
    return response
