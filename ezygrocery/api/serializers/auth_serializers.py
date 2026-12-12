from django.contrib.auth import get_user_model
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from ezygrocery.models import Customer, Shop, Rider, Moholla

User = get_user_model()

ROLE_CHOICES = (
    ('customer', 'Customer'),
    ('shop_owner', 'Shop Owner'),
    ('rider', 'Delivery Person'),
)


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """JWT login with email + password."""
    username_field = User.USERNAME_FIELD


class UserCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    phone = serializers.CharField(max_length=15, required=False, allow_blank=True, default='')
    role = serializers.ChoiceField(choices=ROLE_CHOICES, default='customer')

    # Shop owner fields
    shop_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    shop_address = serializers.CharField(required=False, allow_blank=True)
    shop_phone = serializers.CharField(max_length=15, required=False, allow_blank=True)
    moholla_id = serializers.IntegerField(required=False, allow_null=True)

    # Rider fields
    nid = serializers.CharField(max_length=20, required=False, allow_blank=True)
    driving_license = serializers.CharField(max_length=50, required=False, allow_blank=True)
    bike_registration = serializers.CharField(max_length=50, required=False, allow_blank=True)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('This email is already registered.')
        return value.lower()

    def validate(self, attrs):
        role = attrs.get('role', 'customer')
        if role == 'shop_owner':
            missing = [f for f in ('shop_name', 'shop_address', 'shop_phone', 'moholla_id') if not attrs.get(f)]
            if missing:
                raise serializers.ValidationError({
                    'role': 'Shop name, address, phone, and moholla are required for shop owners.',
                })
            if not Moholla.objects.filter(pk=attrs['moholla_id'], is_active=True).exists():
                raise serializers.ValidationError({'moholla_id': 'Invalid moholla selected.'})
        elif role == 'rider':
            missing = [f for f in ('nid', 'driving_license', 'bike_registration', 'phone') if not attrs.get(f)]
            if missing:
                raise serializers.ValidationError({
                    'role': 'NID, driving license, bike registration, and phone are required for delivery persons.',
                })
            if Rider.objects.filter(nid=attrs['nid']).exists():
                raise serializers.ValidationError({'nid': 'This NID is already registered.'})
        return attrs

    def _unique_shop_slug(self, name):
        base = slugify(name) or 'shop'
        slug = base
        n = 1
        while Shop.objects.filter(slug=slug).exists():
            slug = f'{base}-{n}'
            n += 1
        return slug

    def create(self, validated_data):
        role = validated_data.pop('role', 'customer')
        shop_fields = {
            'shop_name': validated_data.pop('shop_name', ''),
            'shop_address': validated_data.pop('shop_address', ''),
            'shop_phone': validated_data.pop('shop_phone', ''),
            'moholla_id': validated_data.pop('moholla_id', None),
        }
        rider_fields = {
            'nid': validated_data.pop('nid', ''),
            'driving_license': validated_data.pop('driving_license', ''),
            'bike_registration': validated_data.pop('bike_registration', ''),
        }
        phone = validated_data.pop('phone', '')
        password = validated_data.pop('password')

        user = User.objects.create_user(password=password, phone=phone, **validated_data)

        if role == 'customer':
            Customer.objects.create(user=user, phone=phone)
        elif role == 'shop_owner':
            moholla = Moholla.objects.get(pk=shop_fields['moholla_id'])
            Shop.objects.create(
                owner=user,
                name=shop_fields['shop_name'],
                slug=self._unique_shop_slug(shop_fields['shop_name']),
                moholla=moholla,
                address=shop_fields['shop_address'],
                phone=shop_fields['shop_phone'],
                email=user.email,
                is_active=True,
                is_verified=False,
            )
        elif role == 'rider':
            Rider.objects.create(
                user=user,
                nid=rider_fields['nid'],
                driving_license=rider_fields['driving_license'],
                bike_registration=rider_fields['bike_registration'],
                phone=phone,
                is_active=False,
            )

        user._registered_role = role
        return user
