from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework.throttling import AnonRateThrottle

from django.contrib.auth import get_user_model

from ezygrocery.models import Customer, Shop, Rider

from ..exceptions import success_response, error_response
from ..serializers.common import UserSerializer, ChangePasswordSerializer
from ..serializers.auth_serializers import UserCreateSerializer, EmailTokenObtainPairSerializer
from ..serializers.customer import CustomerSerializer, CustomerUpdateSerializer

User = get_user_model()


def _user_roles(user):
    return {
        'customer': Customer.objects.filter(user=user).exists(),
        'shop_owner': Shop.objects.filter(owner=user, is_active=True).exists(),
        'rider': Rider.objects.filter(user=user, is_active=True).exists(),
        'superuser': user.is_superuser,
    }


def _primary_role(user, registered=None):
    roles = _user_roles(user)
    if registered:
        return registered
    if roles['superuser']:
        return 'superuser'
    if roles['shop_owner']:
        return 'shop_owner'
    if roles['rider']:
        return 'rider'
    if roles['customer']:
        return 'customer'
    return 'customer'


class AuthRateThrottle(AnonRateThrottle):
    scope = 'auth'


class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = UserCreateSerializer
    throttle_classes = [AuthRateThrottle]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        role = getattr(user, '_registered_role', 'customer')
        return success_response(
            {
                'user': UserSerializer(user).data,
                'roles': _user_roles(user),
                'primary_role': role,
            },
            message='Registration successful',
            status_code=status.HTTP_201_CREATED,
        )


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = UserSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(serializer.data, message='Profile updated')


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data['old_password']):
            return error_response('Current password is incorrect', code='invalid_password', status_code=400)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save()
        return success_response(message='Password changed successfully')


class CustomerProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CustomerSerializer

    def get_object(self):
        customer, _ = Customer.objects.get_or_create(
            user=self.request.user,
            defaults={'phone': self.request.user.phone or ''},
        )
        return customer

    def update(self, request, *args, **kwargs):
        customer = self.get_object()
        serializer = CustomerUpdateSerializer(customer, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(CustomerSerializer(customer).data, message='Customer profile updated')


class MeView(APIView):
    """Current user profile with role flags for multi-role routing."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        roles = _user_roles(user)
        return success_response({
            'user': UserSerializer(user).data,
            'roles': roles,
            'primary_role': _primary_role(user),
        })


class TokenObtainPairWrappedView(TokenObtainPairView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]
    serializer_class = EmailTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            data = response.data
            user = User.objects.filter(email__iexact=request.data.get('email', '')).first()
            payload = dict(data)
            if user:
                payload['roles'] = _user_roles(user)
                payload['primary_role'] = _primary_role(user)
                payload['user'] = UserSerializer(user).data
            return success_response(payload, message='Login successful')
        return response


class TokenRefreshWrappedView(TokenRefreshView):
    # Refresh needs a valid refresh token, so the strict per-IP login limit isn't
    # needed here; with shared mobile IPs it would log many users out (D7).
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle]

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            return success_response(response.data)
        return response
