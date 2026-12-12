from rest_framework.exceptions import ValidationError

from ezygrocery.models import Shop


class ShopContextMixin:
    shop_header = 'HTTP_X_SHOP_ID'

    def get_owner_shops(self):
        return Shop.objects.filter(owner=self.request.user, is_active=True)

    def get_active_shop(self):
        """The shop this request acts on.

        X-Shop-Id header (or ?shop_id=) picks one of the owner's shops. Without it,
        an owner with exactly one shop gets that shop; an owner with several must
        choose, so we never silently edit the wrong shop (M9).
        """
        shops = self.get_owner_shops()
        shop_id = self.request.headers.get('X-Shop-Id') or self.request.query_params.get('shop_id')
        if shop_id:
            if not str(shop_id).isdigit():
                return None
            return shops.filter(id=shop_id).first()
        first_two = list(shops[:2])
        if len(first_two) > 1:
            raise ValidationError({
                'shop_id': 'You own several shops. Send the X-Shop-Id header to choose one.',
            }, code='shop_required')
        return first_two[0] if first_two else None

    def get_shop_or_error(self):
        return self.get_active_shop()
