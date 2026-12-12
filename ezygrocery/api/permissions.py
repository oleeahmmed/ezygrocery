from rest_framework.permissions import BasePermission, SAFE_METHODS

from ezygrocery.models import Shop, Rider, Customer


class IsCustomer(BasePermission):
    """User must have a Customer profile (registration creates one). Superusers may access for testing."""
    message = 'Customer account required.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        return Customer.objects.filter(user=request.user).exists()


class IsShopOwner(BasePermission):
    message = 'Shop owner account required.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return Shop.objects.filter(owner=request.user, is_active=True).exists()


class IsRiderAccount(BasePermission):
    """Any registered rider (including pending activation)."""
    message = 'Rider account required.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return Rider.objects.filter(user=request.user).exists()


class IsRider(BasePermission):
    message = 'Rider account required.'

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return Rider.objects.filter(user=request.user, is_active=True).exists()


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


class IsShopOwnerOfObject(BasePermission):
    def has_object_permission(self, request, view, obj):
        shop = getattr(obj, 'shop', obj)
        if isinstance(shop, Shop):
            return shop.owner == request.user
        return False


class IsOrderShopOwner(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.shop.owner == request.user


class IsOrderRider(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.rider and obj.rider.user == request.user


class IsOrderCustomer(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.user == request.user


class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS


# Shared permission tuples
CUSTOMER_API_PERMISSIONS = [IsCustomer]
SHOP_API_PERMISSIONS = [IsShopOwner]
RIDER_API_PERMISSIONS = [IsRider]
ADMIN_API_PERMISSIONS = [IsSuperAdmin]
