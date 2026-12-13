from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.db.models.signals import pre_save
from django.dispatch import receiver
from decimal import Decimal


# ==================== CUSTOM USER ====================

class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The email address must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Email-based login; username removed."""
    username = None
    email = models.EmailField(_('email address'), unique=True)
    phone = models.CharField(max_length=15, blank=True, default='', verbose_name='ফোন নম্বর')

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name']

    class Meta:
        verbose_name = _('user')
        verbose_name_plural = _('users')

    def __str__(self):
        return self.email


# ==================== BASE MODELS ====================

class TimeStampedModel(models.Model):
    """Abstract base model with timestamp fields"""
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="তৈরির সময়")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="আপডেটের সময়")
    
    class Meta:
        abstract = True


class SEOModel(TimeStampedModel):
    """Abstract base model for SEO fields with timestamps"""
    # Meta Tags
    meta_title = models.CharField(max_length=60, blank=True, help_text="SEO title (max 60 characters)")
    meta_description = models.TextField(max_length=160, blank=True, help_text="SEO description (max 160 characters)")
    meta_keywords = models.CharField(max_length=255, blank=True, help_text="SEO keywords (comma separated)")
    
    # Open Graph Tags
    og_title = models.CharField(max_length=60, blank=True, help_text="Open Graph title")
    og_description = models.TextField(max_length=160, blank=True, help_text="Open Graph description")
    og_image = models.ImageField(upload_to='seo/', null=True, blank=True, help_text="Open Graph image (1200x630px)")
    og_type = models.CharField(max_length=50, default='website', blank=True, help_text="Open Graph type")
    
    # Twitter Card Tags
    twitter_card = models.CharField(max_length=50, default='summary_large_image', blank=True)
    twitter_title = models.CharField(max_length=60, blank=True)
    twitter_description = models.TextField(max_length=160, blank=True)
    twitter_image = models.ImageField(upload_to='seo/twitter/', null=True, blank=True)
    
    # Canonical URL
    canonical_url = models.URLField(blank=True, help_text="Canonical URL for this page")
    
    # Robots Meta
    robots_index = models.BooleanField(default=True, help_text="Allow search engines to index")
    robots_follow = models.BooleanField(default=True, help_text="Allow search engines to follow links")
    
    class Meta:
        abstract = True


def get_store_brand_name():
    """Site name from StoreSettings (DB) — never hardcode branding in templates."""
    try:
        return StoreSettings.get_settings().store_name or ''
    except Exception:
        return ''


def _brand_title_suffix():
    brand = get_store_brand_name()
    return f' | {brand}' if brand else ''


# ==================== মহল্লা এবং দোকান ====================

def shop_selling_q(prefix=''):
    """Q for shops that may sell now: active, verified by admin, not suspended (M5, M17).

    Time-based, so build it per request — never in a class-level queryset.
    """
    return models.Q(**{f'{prefix}is_active': True, f'{prefix}is_verified': True}) & (
        models.Q(**{f'{prefix}suspended_until__isnull': True})
        | models.Q(**{f'{prefix}suspended_until__lte': timezone.now()})
    )


class ShopQuerySet(models.QuerySet):
    def selling(self):
        return self.filter(shop_selling_q())


class ShopProductQuerySet(models.QuerySet):
    def available(self):
        """Active products of shops that can sell right now."""
        return self.filter(shop_selling_q('shop__'), is_active=True)


class Moholla(SEOModel):
    """মহল্লা/এলাকা with SEO"""
    name = models.CharField(max_length=200, verbose_name="মহল্লার নাম")
    slug = models.SlugField(unique=True, verbose_name="স্লাগ")
    area_code = models.CharField(max_length=50, unique=True, verbose_name="এরিয়া কোড")
    description = models.TextField(blank=True, verbose_name="বিবরণ")
    image = models.ImageField(upload_to='mohollas/', blank=True, null=True, verbose_name="ছবি")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    serial = models.PositiveIntegerField(default=0, help_text="Display order")
    
    class Meta:
        verbose_name = "মহল্লা"
        verbose_name_plural = "মহল্লা সমূহ"
        ordering = ['serial', 'name']
    
    def __str__(self):
        return self.name
    
    def get_absolute_url(self):
        return f"/area/{self.slug}/"
    
    def get_meta_title(self):
        return self.meta_title or f"{self.name} - স্থানীয় দোকান{_brand_title_suffix()}"
    
    def get_meta_description(self):
        return self.meta_description or f"{self.name} এলাকার সেরা দোকান থেকে কিনুন। তাজা পণ্য, দ্রুত ডেলিভারি।"


class Shop(SEOModel):
    """দোকান with full SEO"""
    name = models.CharField(max_length=200, verbose_name="দোকানের নাম")
    slug = models.SlugField(unique=True, verbose_name="স্লাগ")
    # PROTECT: a shop with orders must be deactivated, not deleted (M11).
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name='shops', verbose_name="মালিক")
    moholla = models.ForeignKey(Moholla, on_delete=models.PROTECT, related_name='shops', verbose_name="মহল্লা")
    address = models.TextField(verbose_name="ঠিকানা")
    phone = models.CharField(max_length=15, verbose_name="ফোন নম্বর")
    email = models.EmailField(blank=True, verbose_name="ইমেইল")
    logo = models.ImageField(upload_to='shop_logos/', blank=True, null=True, verbose_name="লোগো")
    banner = models.ImageField(upload_to='shop_banners/', blank=True, null=True, verbose_name="ব্যানার")
    gallery_image_1 = models.ImageField(upload_to='shop_gallery/', blank=True, null=True, verbose_name="গ্যালারি ছবি ১", help_text="Category page — main side image")
    gallery_image_2 = models.ImageField(upload_to='shop_gallery/', blank=True, null=True, verbose_name="গ্যালারি ছবি ২", help_text="Category page — wide banner below")
    gallery_image_3 = models.ImageField(upload_to='shop_gallery/', blank=True, null=True, verbose_name="গ্যালারি ছবি ৩", help_text="Category page — optional extra image")
    owner_photo = models.ImageField(upload_to='shop_owners/', blank=True, null=True, verbose_name="মালিকের ছবি")
    about_text = models.TextField(blank=True, verbose_name="About / extended description", help_text="Extra paragraphs for category shop page")
    description = models.TextField(blank=True, verbose_name="দোকানের বিবরণ")
    business_type = models.CharField(max_length=100, blank=True, help_text="e.g., Grocery Store")
    opening_hours = models.TextField(blank=True, help_text="e.g., Mon-Sat: 9AM-9PM")
    price_range = models.CharField(max_length=50, blank=True, help_text="e.g., $, $$")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    is_verified = models.BooleanField(default=False, verbose_name="যাচাইকৃত")
    serial = models.PositiveIntegerField(default=0, verbose_name="সিরিয়াল")
    total_cancellations = models.PositiveIntegerField(default=0)
    suspended_until = models.DateTimeField(null=True, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=10.0)
    last_penalty_date = models.DateTimeField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name="অক্ষাংশ", help_text="Shop location latitude")
    longitude = models.DecimalField(max_digits=11, decimal_places=7, null=True, blank=True, verbose_name="দ্রাঘিমাংশ", help_text="Shop location longitude")

    objects = ShopQuerySet.as_manager()
    
    class Meta:
        verbose_name = "দোকান"
        verbose_name_plural = "দোকান সমূহ"
        ordering = ['serial', 'name']
    
    def __str__(self):
        return f"{self.name} - {self.moholla.name}"
    
    def get_absolute_url(self):
        return f"/shop/{self.slug}/"
    
    def get_meta_title(self):
        return self.meta_title or f"{self.name} - {self.moholla.name}{_brand_title_suffix()}"
    
    def get_meta_description(self):
        desc = f"{self.name} থেকে কিনুন {self.moholla.name} এ।"
        if self.description:
            desc += f" {self.description[:100]}"
        return self.meta_description or desc
    
    def get_og_image_url(self):
        if self.og_image:
            return self.og_image.url
        elif self.banner:
            return self.banner.url
        elif self.logo:
            return self.logo.url
        return None
    
    def total_sales(self):
        from django.db.models import Sum
        total = self.orders.filter(status='delivered').aggregate(total=Sum('total_amount'))['total']
        return total or 0
    
    def total_orders(self):
        return self.orders.count()
    
    def total_products(self):
        return self.shop_products.filter(is_active=True).count()

    @property
    def can_sell(self):
        if not self.is_active or not self.is_verified:
            return False
        return not (self.suspended_until and self.suspended_until > timezone.now())
    
    def get_available_master_products(self):
        """Get master products not yet added to this shop"""
        linked_ids = self.shop_products.values_list('master_product_id', flat=True)
        return MasterProduct.objects.filter(is_active=True).exclude(id__in=linked_ids)
    
    def get_linked_master_products(self):
        """Get master products already added to this shop"""
        return MasterProduct.objects.filter(
            id__in=self.shop_products.values_list('master_product_id', flat=True),
            is_active=True
        )
    
    def add_products_from_master(self, master_products, cost_price=None, selling_price=None, stock=10):
        """
        Add multiple master products to this shop
        Returns tuple of (created_count, skipped_count)
        """
        from .models import ShopProduct
        return ShopProduct.bulk_create_from_master(
            shop=self,
            master_products=master_products,
            cost_price=cost_price,
            selling_price=selling_price,
            stock=stock
        )


# ==================== ক্যাটাগরি ====================

class Category(SEOModel):
    name = models.CharField(max_length=100, verbose_name="ক্যাটাগরির নাম")
    slug = models.SlugField(unique=True, verbose_name="স্লাগ")
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children', verbose_name="প্যারেন্ট ক্যাটাগরি")
    image = models.ImageField(upload_to='categories/', null=True, blank=True, verbose_name="ছবি")
    image_url = models.URLField(max_length=500, blank=True, verbose_name="ছবি URL", help_text="Remote image URL when no file is uploaded")
    icon = models.CharField(max_length=50, blank=True, verbose_name="আইকন", help_text="Font Awesome icon class e.g. fa-apple-alt")
    description = models.TextField(blank=True, help_text="Category description for SEO")
    serial = models.PositiveIntegerField(default=0, help_text="Display order")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    
    class Meta:
        verbose_name = "ক্যাটাগরি"
        verbose_name_plural = "ক্যাটাগরি সমূহ"
        ordering = ['serial', 'name']
    
    def __str__(self):
        if self.parent:
            return f"{self.parent.name} > {self.name}"
        return self.name
    
    @property
    def is_parent(self):
        return self.parent is None
    
    @property
    def is_child(self):
        return self.parent is not None
    
    def get_all_children(self):
        """Get all child categories"""
        return Category.objects.filter(parent=self, is_active=True).order_by('serial', 'name')
    
    def get_product_count(self):
        """Get total products in this category and its children"""
        from django.db.models import Q
        if self.is_parent:
            child_ids = self.children.values_list('id', flat=True)
            return MasterProduct.objects.filter(
                Q(category=self) | Q(category__in=child_ids), is_active=True
            ).count()
        return self.master_products.filter(is_active=True).count()
    
    def get_absolute_url(self):
        return f"/category/{self.slug}/"
    
    def get_meta_title(self):
        return self.meta_title or f"{self.name}{_brand_title_suffix()}"
    
    def get_meta_description(self):
        return self.meta_description or f"{self.name} ক্যাটাগরির সেরা পণ্য কিনুন।"
    
    def get_og_image_url(self):
        if self.og_image:
            return self.og_image.url
        elif self.image:
            return self.image.url
        return None


# ==================== মূল পণ্য সিস্টেম ====================

class MasterProduct(SEOModel):
    """মূল পণ্য - সিস্টেমে একবার তৈরি হবে"""
    SALE_MODE_PACK = 'pack'
    SALE_MODE_WEIGHT = 'weight'
    SALE_MODE_CHOICES = [
        (SALE_MODE_PACK, 'Per pack / piece'),
        (SALE_MODE_WEIGHT, 'Per kg (loose)'),
    ]

    name = models.CharField(max_length=200, verbose_name="পণ্যের নাম")
    name_bn = models.CharField(max_length=200, blank=True, verbose_name="বাংলা নাম", help_text="Customers can search by this name, e.g. মিনিকেট চাল")
    slug = models.SlugField(unique=True, verbose_name="স্লাগ")
    sku = models.CharField(max_length=100, unique=True, verbose_name="SKU")
    barcode = models.CharField(max_length=100, blank=True, verbose_name="বারকোড")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='master_products', verbose_name="ক্যাটাগরি")
    description = models.TextField(verbose_name="বিবরণ")
    short_description = models.CharField(max_length=255, blank=True, verbose_name="সংক্ষিপ্ত বিবরণ")
    features = models.TextField(blank=True, verbose_name="বৈশিষ্ট্য")
    image = models.ImageField(upload_to='master_products/', blank=True, null=True, verbose_name="মূল ছবি")
    image_2 = models.ImageField(upload_to='master_products/', blank=True, null=True, verbose_name="ছবি ২")
    image_3 = models.ImageField(upload_to='master_products/', blank=True, null=True, verbose_name="ছবি ৩")
    product_image_url = models.URLField(blank=True, verbose_name="পণ্যের ছবি URL", help_text="If no image uploaded, use this URL")
    brand = models.CharField(max_length=100, blank=True, verbose_name="ব্র্যান্ড")
    model_number = models.CharField(max_length=100, blank=True, verbose_name="মডেল নম্বর")
    weight = models.CharField(max_length=50, blank=True, verbose_name="ওজন")
    weight_kg = models.DecimalField(
        max_digits=8, decimal_places=3, null=True, blank=True,
        verbose_name="ওজন (কেজি)", help_text="Numeric weight in kg for delivery calculation",
    )
    sale_mode = models.CharField(
        max_length=10,
        choices=SALE_MODE_CHOICES,
        default=SALE_MODE_PACK,
        verbose_name="বিক্রয় ধরন",
        help_text="pack = per piece/pack; weight = per kg (loose items)",
    )
    min_order_qty = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('1'),
        verbose_name="ন্যূনতম অর্ডার পরিমাণ",
    )
    qty_step = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('1'),
        verbose_name="পরিমাণ স্টেপ",
    )
    dimensions = models.CharField(max_length=100, blank=True, verbose_name="মাপ")
    gtin = models.CharField(max_length=50, blank=True, verbose_name="GTIN")
    mpn = models.CharField(max_length=100, blank=True, verbose_name="MPN")
    mrp = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="MRP")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    
    class Meta:
        verbose_name = "মূল পণ্য"
        verbose_name_plural = "মূল পণ্য সমূহ"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['sku']),
            models.Index(fields=['barcode']),
            models.Index(fields=['category']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.sku})"

    def apply_sale_mode_defaults(self):
        """Fill missing sale-mode defaults without overriding explicit shop values."""
        if self.sale_mode == self.SALE_MODE_WEIGHT:
            if self.min_order_qty is None:
                self.min_order_qty = Decimal('0.25')
            if self.qty_step is None:
                self.qty_step = Decimal('0.25')
            if self.weight_kg is None:
                self.weight_kg = Decimal('1')
        else:
            if self.min_order_qty is None:
                self.min_order_qty = Decimal('1')
            if self.qty_step is None:
                self.qty_step = Decimal('1')

    def save(self, *args, **kwargs):
        self.apply_sale_mode_defaults()
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return f"/product/{self.slug}/"
    
    def total_shops_selling(self):
        return self.shop_products.filter(is_active=True).count()
    
    def lowest_price(self):
        from django.db.models import Min
        result = self.shop_products.filter(is_active=True).aggregate(
            min_price=Min('selling_price')
        )
        return result['min_price']
    
    def highest_price(self):
        from django.db.models import Max
        result = self.shop_products.filter(is_active=True).aggregate(
            max_price=Max('selling_price')
        )
        return result['max_price']
    
    def average_rating(self):
        from django.db.models import Avg
        result = self.master_reviews.filter(is_approved=True).aggregate(
            avg_rating=Avg('rating')
        )
        return result['avg_rating'] or 0
    
    def total_reviews(self):
        return self.master_reviews.filter(is_approved=True).count()


class ShopProduct(TimeStampedModel):
    """দোকানের পণ্য"""
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='shop_products', verbose_name="দোকান")
    master_product = models.ForeignKey(MasterProduct, on_delete=models.CASCADE, related_name='shop_products', verbose_name="মূল পণ্য")
    shop_sku = models.CharField(max_length=100, blank=True, verbose_name="দোকানের SKU")
    product_image_url = models.URLField(blank=True, verbose_name="পণ্যের ছবি URL", help_text="Override product image with this URL")
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="ক্রয় মূল্য")
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="বিক্রয় মূল্য")
    discount_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="ছাড়ের মূল্য")
    stock = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('0'),
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name="স্টক",
    )
    low_stock_alert = models.PositiveIntegerField(default=10, verbose_name="কম স্টক সতর্কতা")
    location_in_shop = models.CharField(max_length=100, blank=True, verbose_name="দোকানে অবস্থান")
    notes = models.TextField(blank=True, verbose_name="নোট")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    is_featured = models.BooleanField(default=False, verbose_name="ফিচারড")

    objects = ShopProductQuerySet.as_manager()
    
    class Meta:
        verbose_name = "দোকানের পণ্য"
        verbose_name_plural = "দোকানের পণ্য সমূহ"
        ordering = ['-created_at']
        unique_together = ['shop', 'master_product']
        indexes = [
            models.Index(fields=['shop', 'is_active']),
            models.Index(fields=['master_product', 'is_active']),
        ]
    
    def __str__(self):
        return f"{self.master_product.name} - {self.shop.name}"
    
    def save(self, *args, **kwargs):
        """Auto-generate shop_sku if not provided"""
        if not self.shop_sku:
            self.shop_sku = f"{self.shop.slug[:3].upper()}-{self.master_product.sku}"
        
        # Auto-set cost_price if not provided (70% of selling price)
        if not self.cost_price and self.selling_price:
            self.cost_price = self.selling_price * Decimal('0.70')
        
        # Auto-set selling_price from MRP if not provided
        if not self.selling_price and self.master_product:
            self.selling_price = self.master_product.mrp
            if not self.cost_price:
                self.cost_price = self.selling_price * Decimal('0.70')
        
        super().save(*args, **kwargs)
    
    @property
    def is_on_sale(self):
        return self.discount_price is not None and self.discount_price < self.selling_price
    
    @property
    def final_price(self):
        return self.discount_price if self.is_on_sale else self.selling_price
    
    @property
    def discount_percentage(self):
        if self.discount_price and self.selling_price > 0:
            return ((self.selling_price - self.discount_price) / self.selling_price) * 100
        return 0
    
    @property
    def savings(self):
        """Calculate savings amount when on sale"""
        if self.is_on_sale:
            return self.selling_price - self.discount_price
        return 0
    
    @property
    def profit_margin(self):
        return self.final_price - self.cost_price
    
    @property
    def profit_percentage(self):
        if self.cost_price > 0:
            return ((self.final_price - self.cost_price) / self.cost_price) * 100
        return 0
    
    @property
    def is_low_stock(self):
        return self.stock <= self.low_stock_alert
    
    @property
    def is_out_of_stock(self):
        return self.stock <= 0
    
    @property
    def product_image(self):
        """Get product image - shop override or master product image"""
        if self.product_image_url:
            return self.product_image_url
        if self.master_product.image:
            return self.master_product.image.url
        if self.master_product.product_image_url:
            return self.master_product.product_image_url
        return None
    
    def get_absolute_url(self):
        return f"/shop/{self.shop.slug}/product/{self.master_product.slug}/"
    
    @classmethod
    def bulk_create_from_master(cls, shop, master_products, cost_price=None, selling_price=None, stock=10):
        """
        Bulk create shop products from master products
        Returns tuple of (created_count, skipped_count)
        """
        created_count = 0
        skipped_count = 0
        
        for master_product in master_products:
            if cls.objects.filter(shop=shop, master_product=master_product).exists():
                skipped_count += 1
                continue
            
            final_selling = selling_price or master_product.mrp
            final_cost = cost_price or (final_selling * Decimal('0.70'))
            
            cls.objects.create(
                shop=shop,
                master_product=master_product,
                cost_price=final_cost,
                selling_price=final_selling,
                stock=stock,
                is_active=True
            )
            created_count += 1
        
        return created_count, skipped_count

    def decrement_stock(self, quantity):
        """Reduce stock atomically; fails if another order took the stock first."""
        if quantity <= 0:
            raise ValueError('Quantity must be positive')
        updated = ShopProduct.objects.filter(pk=self.pk, stock__gte=quantity).update(
            stock=models.F('stock') - quantity, updated_at=timezone.now(),
        )
        if not updated:
            raise ValueError(f'Insufficient stock for {self.master_product.name}')
        self.refresh_from_db(fields=['stock', 'updated_at'])

    def increment_stock(self, quantity):
        """Restore stock after order cancellation."""
        if quantity <= 0:
            return
        ShopProduct.objects.filter(pk=self.pk).update(
            stock=models.F('stock') + quantity, updated_at=timezone.now(),
        )
        self.refresh_from_db(fields=['stock', 'updated_at'])


class MasterProductReview(TimeStampedModel):
    """মূল পণ্যের রিভিউ"""
    master_product = models.ForeignKey(MasterProduct, on_delete=models.CASCADE, related_name='master_reviews', verbose_name="মূল পণ্য")
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="ব্যবহারকারী")
    shop = models.ForeignKey(Shop, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="দোকান")
    rating = models.PositiveIntegerField(validators=[MinValueValidator(1)], verbose_name="রেটিং")
    title = models.CharField(max_length=200, verbose_name="রিভিউ শিরোনাম")
    comment = models.TextField(verbose_name="মন্তব্য")
    is_verified_purchase = models.BooleanField(default=False, verbose_name="যাচাইকৃত ক্রয়")
    is_approved = models.BooleanField(default=False, verbose_name="অনুমোদিত")
    
    class Meta:
        verbose_name = "মূল পণ্য রিভিউ"
        verbose_name_plural = "মূল পণ্য রিভিউ সমূহ"
        ordering = ['-created_at']
        unique_together = ['master_product', 'user']
    
    def __str__(self):
        return f"{self.master_product.name} - {self.rating}★ by {self.user.email}"


# ==================== কার্ট সিস্টেম ====================

class Cart(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, null=True, blank=True)

    class Meta:
        constraints = [
            # One cart per user (M13); guests are keyed by session.
            models.UniqueConstraint(
                fields=['user'], condition=models.Q(user__isnull=False), name='unique_cart_per_user',
            ),
        ]

    @classmethod
    def for_user(cls, user):
        """get_or_create that survives two requests creating the cart at once."""
        from django.db import IntegrityError
        try:
            return cls.objects.get_or_create(user=user)[0]
        except IntegrityError:
            return cls.objects.get(user=user)
    
    def __str__(self):
        if self.user:
            return f"Cart - {self.user.email}"
        return f"Cart - {self.session_key}"
    
    @property
    def total_price(self):
        from decimal import Decimal
        total = Decimal('0.00')
        for item in self.items.select_related('shop_product').all():
            total += item.total_price
        return total
    
    @property
    def total_items(self):
        from django.db.models import Sum
        total = self.items.aggregate(total=Sum('quantity'))['total']
        return total or 0


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    shop_product = models.ForeignKey(ShopProduct, on_delete=models.CASCADE, verbose_name="দোকানের পণ্য")
    quantity = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('1'),
        validators=[MinValueValidator(Decimal('0.001'))],
        verbose_name="পরিমাণ",
    )
    
    class Meta:
        unique_together = ['cart', 'shop_product']
    
    def __str__(self):
        return f"{self.quantity} x {self.shop_product.master_product.name}"
    
    @property
    def total_price(self):
        if not self.shop_product or not self.quantity:
            return 0
        return self.shop_product.final_price * self.quantity



# ==================== কাস্টমার ====================

class Customer(TimeStampedModel):
    """কাস্টমার প্রোফাইল"""
    GENDER_CHOICES = [
        ('male', 'পুরুষ'),
        ('female', 'মহিলা'),
        ('other', 'অন্যান্য'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer_profile')
    
    # Basic Info
    phone = models.CharField(max_length=15, blank=True, verbose_name="ফোন নম্বর")
    alt_phone = models.CharField(max_length=15, blank=True, verbose_name="বিকল্প ফোন")
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True, verbose_name="লিঙ্গ")
    date_of_birth = models.DateField(null=True, blank=True, verbose_name="জন্মতারিখ")
    avatar = models.ImageField(upload_to='customers/', blank=True, null=True, verbose_name="ছবি")
    bio = models.TextField(blank=True, verbose_name="বায়ো")
    
    # Location & Address
    default_moholla = models.ForeignKey(Moholla, on_delete=models.SET_NULL, null=True, blank=True, related_name='default_customers', verbose_name="ডিফল্ট মহল্লা")
    default_shop = models.ForeignKey(Shop, on_delete=models.SET_NULL, null=True, blank=True, related_name='default_customers', verbose_name="ডিফল্ট দোকান")
    address = models.TextField(blank=True, verbose_name="ঠিকানা")
    address_label = models.CharField(max_length=50, blank=True, verbose_name="ঠিকানার লেবেল", help_text="যেমন: বাসা, অফিস")
    city = models.CharField(max_length=100, blank=True, verbose_name="শহর")
    postal_code = models.CharField(max_length=10, blank=True, verbose_name="পোস্টাল কোড")
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name="অক্ষাংশ")
    longitude = models.DecimalField(max_digits=11, decimal_places=7, null=True, blank=True, verbose_name="দ্রাঘিমাংশ")
    
    # Preferences
    preferred_payment = models.CharField(max_length=50, blank=True, verbose_name="পছন্দের পেমেন্ট", help_text="COD, bKash, Nagad etc.")
    notification_enabled = models.BooleanField(default=True, verbose_name="নোটিফিকেশন চালু")
    sms_enabled = models.BooleanField(default=True, verbose_name="SMS চালু")
    email_enabled = models.BooleanField(default=True, verbose_name="ইমেইল চালু")
    
    # Stats
    total_spent = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="মোট খরচ")
    loyalty_points = models.PositiveIntegerField(default=0, verbose_name="লয়্যালটি পয়েন্ট")
    
    # Verification
    is_phone_verified = models.BooleanField(default=False, verbose_name="ফোন যাচাইকৃত")
    is_email_verified = models.BooleanField(default=False, verbose_name="ইমেইল যাচাইকৃত")
    
    class Meta:
        verbose_name = "ক্রেতা"
        verbose_name_plural = "ক্রেতা সমূহ"
    
    def __str__(self):
        return f"{self.user.get_full_name() or self.user.email}"
    
    def total_orders(self):
        return Order.objects.filter(user=self.user).count()
    
    def completed_orders(self):
        return Order.objects.filter(user=self.user, status='delivered').count()
    
    def get_location_display(self):
        """Get formatted location display"""
        if self.latitude and self.longitude:
            return f"{self.latitude}, {self.longitude}"
        return "অবস্থান সেট করা হয়নি"


# ==================== রাইডার ====================

class RiderQuerySet(models.QuerySet):
    def serving(self, moholla_id):
        """Active riders covering this pickup area (or covering every area) (M8)."""
        return self.filter(is_active=True).filter(
            models.Q(service_mohollas=moholla_id) | models.Q(service_mohollas__isnull=True)
        ).distinct()


class Rider(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='rider_profile')
    nid = models.CharField(max_length=20, unique=True, verbose_name="NID")
    driving_license = models.CharField(max_length=50)
    bike_registration = models.CharField(max_length=50)
    police_verification = models.BooleanField(default=False)
    phone = models.CharField(max_length=15)
    is_active = models.BooleanField(default=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=5.0)
    total_deliveries = models.PositiveIntegerField(default=0)
    on_time_rate = models.DecimalField(max_digits=5, decimal_places=2, default=100.0)
    service_mohollas = models.ManyToManyField(
        Moholla, blank=True, related_name='riders', verbose_name="সার্ভিস মহল্লা",
        help_text="Areas this rider picks up from. Empty = all areas.",
    )

    objects = RiderQuerySet.as_manager()
    
    def __str__(self):
        return f"{self.user.get_full_name() or self.user.email}"

    def open_orders(self):
        """Unassigned orders ready for pickup in this rider's areas (M8)."""
        qs = Order.objects.filter(rider__isnull=True, status='processing')
        area_ids = list(self.service_mohollas.values_list('id', flat=True))
        if area_ids:
            qs = qs.filter(shop__moholla_id__in=area_ids)
        return qs


# ==================== অর্ডার সিস্টেম ====================

class Order(TimeStampedModel):
    """অর্ডার"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]
    
    DELIVERY_LOCATION_CHOICES = [
        ('inside_dhaka', 'Inside Dhaka'),
        ('outside_dhaka', 'Outside Dhaka')
    ]

    PAYMENT_METHOD_CHOICES = [
        ('cod', 'Cash on Delivery'),
        ('bkash', 'bKash'),
        ('nagad', 'Nagad'),
    ]
    
    # Order history must survive user/shop deletion (M11).
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name='orders', verbose_name="দোকান")
    moholla = models.ForeignKey(
        Moholla, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders', verbose_name="মহল্লা"
    )
    order_number = models.CharField(max_length=20, unique=True)
    checkout_ref = models.CharField(
        max_length=32, blank=True, db_index=True,
        help_text="Same value for all shop orders created by one checkout",
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHOD_CHOICES, default='cod', verbose_name="পেমেন্ট পদ্ধতি"
    )
    payment_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
            ('refunded', 'Refunded'),
        ],
        default='pending',
        verbose_name="পেমেন্ট স্ট্যাটাস",
    )
    coupon_code = models.CharField(max_length=50, blank=True, verbose_name="কুপন কোড")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="ছাড়")
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address = models.TextField()
    delivery_location = models.CharField(max_length=20, choices=DELIVERY_LOCATION_CHOICES, default='inside_dhaka')
    delivery_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    special_instructions = models.TextField(blank=True)
    rider = models.ForeignKey(Rider, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders', verbose_name="রাইডার")
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name="ডেলিভারি ফি")
    expected_delivery_time = models.DateTimeField(null=True, blank=True)
    actual_delivery_time = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=200, blank=True)
    is_viewed = models.BooleanField(default=False, verbose_name='Admin Viewed')
    
    # Location and Distance fields
    customer_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name="কাস্টমার অক্ষাংশ")
    customer_longitude = models.DecimalField(max_digits=11, decimal_places=7, null=True, blank=True, verbose_name="কাস্টমার দ্রাঘিমাংশ")
    delivery_distance = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, verbose_name="ডেলিভারি দূরত্ব (KM)", help_text="Distance from shop to customer in kilometers")
    total_weight_kg = models.DecimalField(
        max_digits=8, decimal_places=3, null=True, blank=True,
        verbose_name="মোট ওজন (কেজি)", help_text="Shop-confirmed total package weight",
    )
    distance_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name="দূরত্ব চার্জ", help_text="Km slab delivery charge",
    )
    weight_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name="ওজন চার্জ", help_text="Weight slab surcharge",
    )
    distance_slab_name = models.CharField(max_length=100, blank=True, verbose_name="দূরত্ব স্ল্যাব")
    weight_slab_name = models.CharField(max_length=100, blank=True, verbose_name="ওজন স্ল্যাব")
    
    # Additional charges
    additional_charge = models.DecimalField(max_digits=8, decimal_places=2, default=0, verbose_name="অতিরিক্ত চার্জ", help_text="Extra charge for heavy items, special handling, etc.")
    additional_charge_reason = models.CharField(max_length=200, blank=True, verbose_name="অতিরিক্ত চার্জের কারণ", help_text="e.g., 'Heavy items (>5kg)', 'Fragile items'")
    
    # Rider earnings tracking
    rider_earning_calculated = models.BooleanField(default=False, verbose_name="রাইডার আর্নিং হিসাব হয়েছে")
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "অর্ডার"
        verbose_name_plural = "অর্ডার সমূহ"
    
    def __str__(self):
        return f"{self.order_number} - {self.shop.name}"
    
    @staticmethod
    def get_new_orders_count(request):
        count = Order.objects.filter(is_viewed=False).count()
        return count if count > 0 else None
    
    def get_items_total(self):
        """Get total amount of all items in order"""
        from django.db.models import Sum, F
        total = self.items.aggregate(
            total=Sum(F('price') * F('quantity'))
        )['total']
        return total or Decimal('0.00')
    
    def get_distance_display(self):
        """Get formatted distance display"""
        if self.delivery_distance:
            return f"{self.delivery_distance} km"
        return "N/A"
    
    def get_delivery_charge_breakdown(self):
        """Get detailed breakdown of delivery charge calculation"""
        breakdown = {
            'items_total': self.get_items_total(),
            'delivery_charge': self.delivery_charge or Decimal('0.00'),
            'distance_charge': self.distance_charge or Decimal('0.00'),
            'weight_charge': self.weight_charge or Decimal('0.00'),
            'total_weight_kg': self.total_weight_kg,
            'distance_slab_name': self.distance_slab_name or '',
            'weight_slab_name': self.weight_slab_name or '',
            'additional_charge': self.additional_charge or Decimal('0.00'),
            'additional_charge_reason': self.additional_charge_reason or '',
            'distance': self.delivery_distance,
            'distance_display': self.get_distance_display(),
            'total': self.total_amount,
        }
        return breakdown
    
    def get_location_display(self):
        """Get formatted location display"""
        if self.customer_latitude and self.customer_longitude:
            return f"{self.customer_latitude}, {self.customer_longitude}"
        return "No location data"
    
    def is_location_available(self):
        """Check if both shop and customer locations are available"""
        return bool(
            self.shop and 
            self.shop.latitude and 
            self.shop.longitude and
            self.customer_latitude and 
            self.customer_longitude
        )
    
    def recalculate_all(self):
        """Recalculate distance, delivery charge, and total amount"""
        # Recalculate distance
        if self.is_location_available():
            self.delivery_distance = self.calculate_distance()
        
        # Recalculate delivery charge
        self.delivery_charge = self.calculate_delivery_charge()
        self.delivery_fee = self.delivery_charge
        
        # Recalculate total amount
        if self.items.exists():
            self.total_amount = self.calculate_total_amount()
        
        self.save()
        return True
    
    def validate_location_data(self):
        """Validate that location data is available and valid"""
        errors = []
        
        # Check shop location
        if not self.shop:
            errors.append("Shop is not set")
        elif not self.shop.latitude or not self.shop.longitude:
            errors.append(f"Shop '{self.shop.name}' does not have location coordinates")
        
        # Check customer location
        if not self.customer_latitude or not self.customer_longitude:
            errors.append("Customer location is not set")
        
        # Validate coordinate ranges
        if self.customer_latitude:
            if not (-90 <= float(self.customer_latitude) <= 90):
                errors.append("Customer latitude must be between -90 and 90")
        
        if self.customer_longitude:
            if not (-180 <= float(self.customer_longitude) <= 180):
                errors.append("Customer longitude must be between -180 and 180")
        
        return errors
    
    def calculate_distance(self):
        """Calculate distance between shop and customer using Haversine formula"""
        from math import radians, sin, cos, sqrt, atan2
        
        # Validate location data first
        errors = self.validate_location_data()
        if errors:
            # Return None if validation fails
            return None
        
        try:
            # Radius of Earth in kilometers
            R = 6371.0
            
            # Convert to radians
            lat1 = radians(float(self.shop.latitude))
            lon1 = radians(float(self.shop.longitude))
            lat2 = radians(float(self.customer_latitude))
            lon2 = radians(float(self.customer_longitude))
            
            # Haversine formula
            dlon = lon2 - lon1
            dlat = lat2 - lat1
            a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
            c = 2 * atan2(sqrt(a), sqrt(1 - a))
            distance = R * c
            
            return round(distance, 2)
        except (ValueError, TypeError) as e:
            # Return None if calculation fails
            return None
    
    def calculate_delivery_charge(self):
        """Calculate total delivery charge via DeliveryService."""
        from ezygrocery.api.services.delivery_service import DeliveryService
        weight = float(self.total_weight_kg or 0)
        distance_km = float(self.delivery_distance) if self.delivery_distance else None
        if distance_km is None and self.customer_latitude and self.customer_longitude:
            calculated = self.calculate_distance()
            if calculated:
                distance_km = float(calculated)
                self.delivery_distance = calculated
        if not self.shop_id:
            settings = StoreSettings.get_settings()
            return settings.base_delivery_charge
        result = DeliveryService.calculate(
            self.shop,
            customer_lat=self.customer_latitude,
            customer_lng=self.customer_longitude,
            distance_km=distance_km,
            weight_kg=weight,
        )
        return Decimal(str(result['delivery_charge']))
    
    def calculate_total_amount(self):
        """Calculate total order amount including items, delivery charge, and additional charges"""
        from django.db.models import Sum, F
        
        # Calculate items total
        items_total = self.items.aggregate(
            total=Sum(F('price') * F('quantity'))
        )['total'] or Decimal('0.00')
        
        delivery = self.delivery_charge or Decimal('0.00')
        additional = self.additional_charge or Decimal('0.00')
        discount = self.discount_amount or Decimal('0.00')
        return items_total - discount + delivery + additional
    
    def apply_delivery_breakdown(self, breakdown):
        """Persist delivery breakdown fields from DeliveryService result."""
        if breakdown.get('distance') is not None:
            self.delivery_distance = Decimal(str(breakdown['distance']))
        if breakdown.get('weight_kg') is not None:
            self.total_weight_kg = Decimal(str(breakdown['weight_kg']))
        self.distance_charge = Decimal(str(breakdown.get('distance_charge', 0)))
        self.weight_charge = Decimal(str(breakdown.get('weight_charge', 0)))
        self.delivery_charge = Decimal(str(breakdown.get('delivery_charge', 0)))
        self.delivery_fee = self.delivery_charge
        slab = breakdown.get('distance_slab') or {}
        wslab = breakdown.get('weight_slab') or {}
        self.distance_slab_name = slab.get('name', '')
        self.weight_slab_name = wslab.get('name', '')

    def calculate_rider_earning(self):
        """Calculate rider earning for this delivery"""
        if not self.rider or not self.delivery_fee:
            return Decimal('0.00')
        
        # Base payout (70% of delivery fee)
        base_payout = self.delivery_fee * Decimal('0.70')
        
        # Distance bonus (if distance > 5km, add 10 taka per extra km)
        distance_bonus = Decimal('0.00')
        if self.delivery_distance and self.delivery_distance > 5:
            extra_km = self.delivery_distance - 5
            distance_bonus = Decimal(str(extra_km)) * Decimal('10.00')
        
        # Check for surge pricing
        surge_bonus = Decimal('0.00')
        active_surge = SurgePolicy.objects.filter(is_active=True).first()
        if active_surge:
            surge_bonus = active_surge.min_amount
        
        total_earning = base_payout + distance_bonus + surge_bonus
        return total_earning
    
    def create_rider_earning(self):
        """Create rider earning entry when order is delivered"""
        if not self.rider or self.rider_earning_calculated:
            return None
        
        total_earning = self.calculate_rider_earning()
        base_payout = self.delivery_fee * Decimal('0.70')
        distance_bonus = Decimal('0.00')
        
        if self.delivery_distance and self.delivery_distance > 5:
            extra_km = self.delivery_distance - 5
            distance_bonus = Decimal(str(extra_km)) * Decimal('10.00')
        
        surge_bonus = total_earning - base_payout - distance_bonus
        
        earning = RiderEarning.objects.create(
            rider=self.rider,
            order=self,
            base_payout=base_payout,
            distance_bonus=distance_bonus,
            surge_bonus=surge_bonus,
            incentive=Decimal('0.00'),
            total=total_earning,
            date=timezone.now().date()
        )
        
        # Update rider stats
        self.rider.total_deliveries += 1
        self.rider.save()
        
        # Mark as calculated
        self.rider_earning_calculated = True
        self.save(update_fields=['rider_earning_calculated'])
        
        return earning


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    # PROTECT: sold products are deactivated, never deleted (M11).
    shop_product = models.ForeignKey(ShopProduct, on_delete=models.PROTECT, verbose_name="দোকানের পণ্য")
    quantity = models.DecimalField(max_digits=10, decimal_places=3)
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price at time of order")
    
    def __str__(self):
        return f"{self.quantity} x {self.shop_product.master_product.name}"
    
    @property
    def subtotal(self):
        if self.price is not None and self.quantity is not None:
            return self.price * self.quantity
        return 0


class Payment(TimeStampedModel):
    """Payment record for an order."""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments', verbose_name="অর্ডার")
    method = models.CharField(max_length=20, verbose_name="পদ্ধতি")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="পরিমাণ")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    transaction_id = models.CharField(max_length=100, blank=True, verbose_name="ট্রানজেকশন ID")
    gateway_response = models.JSONField(null=True, blank=True, verbose_name="গেটওয়ে রেসপন্স")

    class Meta:
        verbose_name = "পেমেন্ট"
        verbose_name_plural = "পেমেন্ট সমূহ"
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.order_number} — {self.method} ({self.status})'


class RefundRequest(TimeStampedModel):
    REFUND_REASON_CHOICES = [
        ('wrong_item', 'Wrong Item'),
        ('missing_item', 'Missing Item'),
        ('damaged', 'Damaged Product'),
        ('merchant_cancel', 'Merchant Cancellation'),
    ]
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE)
    reason = models.CharField(max_length=50, choices=REFUND_REASON_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    is_approved = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)



# ==================== রিপোর্ট ====================

class ShopSalesReport(models.Model):
    """দোকান বিক্রয় রিপোর্ট"""
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name='sales_reports', verbose_name="দোকান")
    date = models.DateField(verbose_name="তারিখ")
    total_orders = models.PositiveIntegerField(default=0, verbose_name="মোট অর্ডার")
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="মোট বিক্রয়")
    total_items_sold = models.PositiveIntegerField(default=0, verbose_name="মোট পণ্য বিক্রিত")
    
    class Meta:
        verbose_name = "বিক্রয় রিপোর্ট"
        verbose_name_plural = "বিক্রয় রিপোর্ট সমূহ"
        unique_together = ['shop', 'date']
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.shop.name} - {self.date} - ৳{self.total_sales}"


# ==================== রাইডার আর্নিং ====================

class RiderCashDeposit(TimeStampedModel):
    rider = models.ForeignKey(Rider, on_delete=models.CASCADE)
    date = models.DateField()
    total_collected = models.DecimalField(max_digits=10, decimal_places=2)
    deposited_amount = models.DecimalField(max_digits=10, decimal_places=2)
    discrepancy = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    deposited_at = models.DateTimeField()
    verified = models.BooleanField(default=False)


class RiderEarning(models.Model):
    rider = models.ForeignKey(Rider, on_delete=models.CASCADE)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, null=True, blank=True)
    base_payout = models.DecimalField(max_digits=8, decimal_places=2)
    distance_bonus = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    surge_bonus = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    incentive = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField()

    class Meta:
        unique_together = ['rider', 'order']


# ==================== ডেলিভারি কনফিগারেশন ====================

class DeliveryZone(models.Model):
    name = models.CharField(max_length=50)
    base_fare = models.DecimalField(max_digits=6, decimal_places=2)


class DistanceSlab(models.Model):
    """Distance-based delivery charge slabs"""
    name = models.CharField(max_length=100, verbose_name="স্ল্যাব নাম", help_text="e.g., 'Within 2 KM', 'Up to 5 KM'")
    min_distance = models.DecimalField(max_digits=5, decimal_places=2, verbose_name="ন্যূনতম দূরত্ব (কিমি)", help_text="Minimum distance in KM")
    max_distance = models.DecimalField(max_digits=5, decimal_places=2, verbose_name="সর্বোচ্চ দূরত্ব (কিমি)", help_text="Maximum distance in KM (use 999 for unlimited)")
    delivery_charge = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="ডেলিভারি চার্জ", help_text="Fixed delivery charge for this distance range")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    serial = models.PositiveIntegerField(default=0, verbose_name="সিরিয়াল", help_text="Display order")
    
    class Meta:
        verbose_name = "দূরত্ব স্ল্যাব"
        verbose_name_plural = "দূরত্ব স্ল্যাব সমূহ"
        ordering = ['serial', 'min_distance']
    
    def __str__(self):
        if self.max_distance >= 999:
            return f"{self.name} ({self.min_distance}+ km) - ৳{self.delivery_charge}"
        return f"{self.name} ({self.min_distance}-{self.max_distance} km) - ৳{self.delivery_charge}"
    
    @classmethod
    def get_charge_for_distance(cls, distance):
        """Get delivery charge for a given distance"""
        if not distance:
            return None
        
        slab = cls.objects.filter(
            is_active=True,
            min_distance__lte=distance,
            max_distance__gte=distance
        ).order_by('min_distance').first()
        
        return slab.delivery_charge if slab else None


class WeightSlab(models.Model):
    """Weight-based delivery surcharge slabs"""
    name = models.CharField(max_length=100, verbose_name="স্ল্যাব নাম", help_text="e.g., 'Up to 10 kg'")
    min_weight_kg = models.DecimalField(max_digits=8, decimal_places=3, verbose_name="ন্যূনতম ওজন (কেজি)")
    max_weight_kg = models.DecimalField(max_digits=8, decimal_places=3, verbose_name="সর্বোচ্চ ওজন (কেজি)", help_text="Use 999 for unlimited")
    surcharge = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="অতিরিক্ত চার্জ", help_text="Fixed surcharge for this weight range")
    is_active = models.BooleanField(default=True, verbose_name="সক্রিয়")
    serial = models.PositiveIntegerField(default=0, verbose_name="সিরিয়াল")

    class Meta:
        verbose_name = "ওজন স্ল্যাব"
        verbose_name_plural = "ওজন স্ল্যাব সমূহ"
        ordering = ['serial', 'min_weight_kg']

    def __str__(self):
        if self.max_weight_kg >= 999:
            return f"{self.name} ({self.min_weight_kg}+ kg) - ৳{self.surcharge}"
        return f"{self.name} ({self.min_weight_kg}-{self.max_weight_kg} kg) - ৳{self.surcharge}"

    @classmethod
    def get_surcharge_for_weight(cls, weight_kg):
        if weight_kg is None:
            return None, None
        slab = cls.objects.filter(
            is_active=True,
            min_weight_kg__lte=weight_kg,
            max_weight_kg__gte=weight_kg,
        ).order_by('min_weight_kg').first()
        if slab:
            return slab.surcharge, slab
        return None, None


class SurgePolicy(models.Model):
    SURGE_TYPE_CHOICES = [
        ('peak_hour', 'Peak Hour'),
        ('bad_weather', 'Bad Weather'),
        ('event', 'Special Event'),
        ('rider_shortage', 'Rider Shortage'),
    ]
    surge_type = models.CharField(max_length=20, choices=SURGE_TYPE_CHOICES)
    min_amount = models.DecimalField(max_digits=6, decimal_places=2)
    max_amount = models.DecimalField(max_digits=6, decimal_places=2)
    is_active = models.BooleanField(default=True)



# ==================== কুপন সিস্টেম ====================

class Coupon(TimeStampedModel):
    code = models.CharField(max_length=50, unique=True)
    discount_type = models.CharField(max_length=20, choices=[
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount')
    ], default='percentage')
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    minimum_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    maximum_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    used_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_public = models.BooleanField(
        default=False,
        help_text="Show this code publicly on the site/API. Private codes still work at checkout.",
    )
    
    def __str__(self):
        return self.code
    
    def is_valid(self):
        now = timezone.now()
        if not self.is_active:
            return False
        if now < self.valid_from or now > self.valid_to:
            return False
        if self.usage_limit and self.used_count >= self.usage_limit:
            return False
        return True
    
    def calculate_discount(self, amount):
        amount = Decimal(str(amount))
        if not self.is_valid() or amount < self.minimum_amount:
            return 0
        
        if self.discount_type == 'percentage':
            discount = (amount * self.discount_value) / 100
            if self.maximum_discount:
                discount = min(discount, self.maximum_discount)
            return discount
        else:
            return self.discount_value


# ==================== প্রোমোশন এবং স্লাইডার ====================

class Promotion(SEOModel):
    """Promotion with SEO"""
    title = models.CharField(max_length=200)
    description = models.TextField()
    image = models.ImageField(upload_to='promotions/')
    link_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    serial = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['serial', '-start_date']
    
    def __str__(self):
        return self.title
    
    def is_valid(self):
        now = timezone.now()
        return self.is_active and self.start_date <= now <= self.end_date


class HeroSlider(TimeStampedModel):
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='hero_sliders/')
    button_text = models.CharField(max_length=50, default='Shop Now')
    button_link = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    serial = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['serial']
    
    def __str__(self):
        return self.title


class SpecialOffer(TimeStampedModel):
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    discount_percentage = models.PositiveIntegerField(null=True, blank=True)
    background_color = models.CharField(max_length=50, default='bg-gradient-to-r from-orange-400 to-red-500')
    button_text = models.CharField(max_length=50, default='এখনই কিনুন')
    button_link = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    serial = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['serial', '-created_at']
    
    def __str__(self):
        return self.title



# ==================== সার্চ ট্র্যাকিং ====================

class SearchQuery(models.Model):
    query = models.CharField(max_length=200)
    count = models.PositiveIntegerField(default=1)
    last_searched = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-count', '-last_searched']
    
    def __str__(self):
        return f"{self.query} ({self.count})"


# ==================== যোগাযোগ ====================

class ContactMessage(TimeStampedModel):
    """Contact form submissions"""
    name = models.CharField(max_length=100, verbose_name='নাম')
    email = models.EmailField(verbose_name='ইমেইল')
    phone = models.CharField(max_length=20, blank=True, verbose_name='ফোন নম্বর')
    subject = models.CharField(max_length=200, verbose_name='বিষয়')
    message = models.TextField(verbose_name='বার্তা')
    is_read = models.BooleanField(default=False, verbose_name='পড়া হয়েছে')
    replied = models.BooleanField(default=False, verbose_name='উত্তর দেওয়া হয়েছে')
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'যোগাযোগ বার্তা'
        verbose_name_plural = 'যোগাযোগ বার্তা'
    
    def __str__(self):
        return f"{self.name} - {self.subject}"


# ==================== ব্লগ ====================

class BlogPost(SEOModel):
    """Blog posts for content marketing and SEO"""
    title = models.CharField(max_length=200, verbose_name='শিরোনাম')
    slug = models.SlugField(unique=True, verbose_name='স্লাগ')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='blog_posts')
    featured_image = models.ImageField(upload_to='blog/', verbose_name='ফিচার ইমেজ')
    excerpt = models.TextField(max_length=300, blank=True, help_text='Short summary (300 chars)')
    content = models.TextField(verbose_name='কন্টেন্ট')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='blog_posts')
    tags = models.CharField(max_length=255, blank=True, help_text='Comma separated tags')
    is_published = models.BooleanField(default=False, verbose_name='প্রকাশিত')
    published_at = models.DateTimeField(null=True, blank=True)
    view_count = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['-published_at', '-created_at']
        verbose_name = 'ব্লগ পোস্ট'
        verbose_name_plural = 'ব্লগ পোস্ট সমূহ'
    
    def __str__(self):
        return self.title
    
    def get_absolute_url(self):
        return f"/blog/{self.slug}/"
    
    def get_meta_title(self):
        suffix = _brand_title_suffix()
        blog_suffix = f'{suffix} ব্লগ' if suffix else ''
        return self.meta_title or f"{self.title}{blog_suffix}"
    
    def get_meta_description(self):
        return self.meta_description or self.excerpt or self.content[:160]
    
    def get_og_image_url(self):
        if self.og_image:
            return self.og_image.url
        elif self.featured_image:
            return self.featured_image.url
        return None



# ==================== FAQ ====================

class FAQ(TimeStampedModel):
    """Frequently Asked Questions with Schema.org support"""
    question = models.CharField(max_length=300, verbose_name='প্রশ্ন')
    answer = models.TextField(verbose_name='উত্তর')
    category = models.CharField(max_length=100, blank=True, help_text='FAQ Category')
    is_active = models.BooleanField(default=True)
    serial = models.PositiveIntegerField(default=0, help_text='Display order')
    
    class Meta:
        ordering = ['serial', '-created_at']
        verbose_name = 'FAQ'
        verbose_name_plural = 'FAQs'
    
    def __str__(self):
        return self.question
    
    @staticmethod
    def get_faq_schema():
        faqs = FAQ.objects.filter(is_active=True)
        if not faqs.exists():
            return None
        
        faq_list = []
        for faq in faqs:
            faq_list.append({
                "@type": "Question",
                "name": faq.question,
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": faq.answer
                }
            })
        
        return {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": faq_list
        }


# ==================== Sitemap Configuration ====================

class SitemapConfig(models.Model):
    """Configuration for XML Sitemap generation"""
    include_products = models.BooleanField(default=True)
    include_categories = models.BooleanField(default=True)
    include_shops = models.BooleanField(default=True)
    include_mohollas = models.BooleanField(default=True)
    include_blog_posts = models.BooleanField(default=True)
    products_priority = models.DecimalField(max_digits=2, decimal_places=1, default=0.8, help_text='0.0 to 1.0')
    categories_priority = models.DecimalField(max_digits=2, decimal_places=1, default=0.7, help_text='0.0 to 1.0')
    shops_priority = models.DecimalField(max_digits=2, decimal_places=1, default=0.6, help_text='0.0 to 1.0')
    products_changefreq = models.CharField(max_length=20, default='daily', choices=[
        ('always', 'Always'),
        ('hourly', 'Hourly'),
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
        ('never', 'Never')
    ])
    
    class Meta:
        verbose_name = 'Sitemap Configuration'
        verbose_name_plural = 'Sitemap Configuration'
    
    def __str__(self):
        return "Sitemap Settings"
    
    def save(self, *args, **kwargs):
        if not self.pk and SitemapConfig.objects.exists():
            existing = SitemapConfig.objects.first()
            self.pk = existing.pk
        super().save(*args, **kwargs)



# ==================== STORE SETTINGS ====================

STORE_SETTINGS_CACHE_KEY = "ezygrocery:store_settings"


class StoreSettings(TimeStampedModel):
    # Basic Information
    store_name = models.CharField(max_length=200, blank=True, default='', verbose_name='স্টোরের নাম')
    logo = models.ImageField(upload_to='store/', null=True, blank=True, verbose_name='লোগো')
    logo_dark = models.ImageField(upload_to='store/', null=True, blank=True, verbose_name='ডার্ক মোড লোগো')
    favicon = models.ImageField(upload_to='store/', null=True, blank=True, verbose_name='ফ্যাভিকন')
    contact_email = models.EmailField(blank=True, default='', verbose_name='যোগাযোগ ইমেইল')
    contact_phone = models.CharField(max_length=20, blank=True, default='', verbose_name='যোগাযোগ নম্বর')
    address = models.TextField(blank=True, default='', verbose_name='ঠিকানা')
    store_description = models.TextField(blank=True, default='', verbose_name='স্টোর বিবরণ')
    
    # Social Media
    facebook_url = models.URLField(blank=True, verbose_name='ফেসবুক লিংক')
    twitter_url = models.URLField(blank=True, verbose_name='টুইটার লিংক')
    instagram_url = models.URLField(blank=True, verbose_name='ইনস্টাগ্রাম লিংক')
    linkedin_url = models.URLField(blank=True, verbose_name='লিংকডইন লিংক')
    youtube_url = models.URLField(blank=True, verbose_name='ইউটিউব লিংক')
    whatsapp_number = models.CharField(max_length=20, blank=True, verbose_name='হোয়াটসঅ্যাপ নম্বর')
    
    # Store Configuration
    currency = models.CharField(max_length=10, default='BDT', verbose_name='কারেন্সি')
    currency_symbol = models.CharField(max_length=5, default='৳', verbose_name='কারেন্সি সিম্বল')
    maintenance_mode = models.BooleanField(default=False, verbose_name='মেইনটেনেন্স মোড')
    
    # Delivery Charge Configuration (global, moholla-based app)
    base_delivery_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=60,
        verbose_name='বেস ডেলিভারি চার্জ',
        help_text='Fallback when no distance slab matches',
    )
    per_km_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=10,
        verbose_name='প্রতি কিলোমিটার চার্জ',
        help_text='Added per km beyond free distance (fallback)',
    )
    free_distance_km = models.DecimalField(
        max_digits=5, decimal_places=2, default=2,
        verbose_name='বেস চার্জে অন্তর্ভুক্ত দূরত্ব (কিমি)',
    )
    minimum_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=200, verbose_name='ন্যূনতম অর্ডার অ্যামাউন্ট')

    # Legacy fields kept for DB compatibility; use base_delivery_charge / per_km_charge in code
    delivery_charge_inside_dhaka = models.DecimalField(max_digits=10, decimal_places=2, default=60, verbose_name='(legacy) ঢাকার ভিতরে বেস')
    delivery_charge_outside_dhaka = models.DecimalField(max_digits=10, decimal_places=2, default=130, verbose_name='(legacy) ঢাকার বাইরে বেস')
    per_km_charge_inside_dhaka = models.DecimalField(max_digits=10, decimal_places=2, default=10, verbose_name='(legacy) ঢাকার ভিতরে per km')
    per_km_charge_outside_dhaka = models.DecimalField(max_digits=10, decimal_places=2, default=15, verbose_name='(legacy) ঢাকার বাইরে per km')
    free_delivery_minimum_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='(deprecated) ফ্রি ডেলিভারি')
    weight_free_kg = models.DecimalField(max_digits=6, decimal_places=2, default=5, verbose_name='(deprecated) ফ্রি ওজন')
    weight_surcharge_per_kg = models.DecimalField(max_digits=8, decimal_places=2, default=8, verbose_name='(deprecated) per kg ওজন')
    
    # Store Policies
    shipping_policy = models.TextField(blank=True, verbose_name='শিপিং পলিসি')
    return_policy = models.TextField(blank=True, verbose_name='রিটার্ন পলিসি')
    privacy_policy = models.TextField(blank=True, verbose_name='প্রাইভেসি পলিসি')
    terms_conditions = models.TextField(blank=True, verbose_name='টার্মস এন্ড কন্ডিশনস')
    about_us = models.TextField(blank=True, verbose_name='আমাদের সম্পর্কে')
    refund_policy = models.TextField(blank=True, verbose_name='রিফান্ড পলিসি')
    
    # SEO Meta Tags
    meta_title = models.CharField(max_length=200, blank=True, default='', verbose_name='মেটা টাইটেল')
    meta_description = models.TextField(blank=True, default='', verbose_name='মেটা ডেস্ক্রিপশন')
    meta_keywords = models.TextField(blank=True, default='', verbose_name='মেটা কিওয়ার্ডস')
    
    # Open Graph Tags
    og_title = models.CharField(max_length=200, blank=True, verbose_name='ওপেন গ্রাফ টাইটেল')
    og_description = models.TextField(blank=True, verbose_name='ওপেন গ্রাফ ডেস্ক্রিপশন')
    og_image = models.ImageField(upload_to='seo/store/', null=True, blank=True, verbose_name='ওপেন গ্রাফ ইমেজ')
    og_type = models.CharField(max_length=50, default='website', blank=True, verbose_name='ওপেন গ্রাফ টাইপ')
    og_site_name = models.CharField(max_length=100, blank=True, verbose_name='ওপেন গ্রাফ সাইট নাম')
    
    # Twitter Card Tags
    twitter_card = models.CharField(max_length=50, default='summary_large_image', blank=True, verbose_name='টুইটার কার্ড টাইপ')
    twitter_title = models.CharField(max_length=200, blank=True, verbose_name='টুইটার টাইটেল')
    twitter_description = models.TextField(blank=True, verbose_name='টুইটার ডেস্ক্রিপশন')
    twitter_image = models.ImageField(upload_to='seo/twitter/', null=True, blank=True, verbose_name='টুইটার ইমেজ')
    twitter_site = models.CharField(max_length=100, blank=True, verbose_name='টুইটার সাইট')
    twitter_creator = models.CharField(max_length=100, blank=True, verbose_name='টুইটার ক্রিয়েটর')
    
    # Canonical & Robots
    canonical_url = models.URLField(blank=True, verbose_name='ক্যানোনিকাল URL')
    robots_index = models.BooleanField(default=True, verbose_name='রোবটস ইন্ডেক্স')
    robots_follow = models.BooleanField(default=True, verbose_name='রোবটস ফলো')
    robots_advanced = models.TextField(blank=True, verbose_name='এডভান্সড রোবটস ডাইরেক্টিভ')
    
    # Facebook Pixel
    facebook_pixel_id = models.CharField(max_length=50, blank=True, verbose_name='ফেসবুক পিক্সেল ID')
    facebook_pixel_enabled = models.BooleanField(default=False, verbose_name='ফেসবুক পিক্সেল সক্রিয়')
    facebook_pixel_debug = models.BooleanField(default=False, verbose_name='ফেসবুক পিক্সেল ডিবাগ মোড')
    facebook_app_id = models.CharField(max_length=100, blank=True, verbose_name='ফেসবুক অ্যাপ ID')
    facebook_page_url = models.URLField(blank=True, verbose_name='ফেসবুক পেজ URL')
    
    # Google Analytics
    google_analytics_id = models.CharField(max_length=50, blank=True, verbose_name='গুগল অ্যানালিটিক্স ID')
    google_analytics_enabled = models.BooleanField(default=False, verbose_name='গুগল অ্যানালিটিক্স সক্রিয়')
    google_analytics_4_id = models.CharField(max_length=50, blank=True, verbose_name='গুগল অ্যানালিটিক্স 4 ID')
    
    # Google Tag Manager
    google_tag_manager_id = models.CharField(max_length=50, blank=True, verbose_name='গুগল ট্যাগ ম্যানেজার ID')
    google_tag_manager_enabled = models.BooleanField(default=False, verbose_name='গুগল ট্যাগ ম্যানেজার সক্রিয়')
    
    # Site Verification
    google_site_verification = models.CharField(max_length=100, blank=True, verbose_name='গুগল সাইট ভেরিফিকেশন')
    bing_site_verification = models.CharField(max_length=100, blank=True, verbose_name='বিং সাইট ভেরিফিকেশন')
    yandex_verification = models.CharField(max_length=100, blank=True, verbose_name='ইয়ানডেক্স ভেরিফিকেশন')
    baidu_verification = models.CharField(max_length=100, blank=True, verbose_name='বাইডু ভেরিফিকেশন')
    
    # Structured Data
    structured_data_organization = models.TextField(blank=True, verbose_name='স্ট্রাকচার্ড ডাটা (অর্গানাইজেশন)')
    structured_data_website = models.TextField(blank=True, verbose_name='স্ট্রাকচার্ড ডাটা (ওয়েবসাইট)')
    structured_data_breadcrumb = models.TextField(blank=True, verbose_name='স্ট্রাকচার্ড ডাটা (ব্রেডক্রাম্ব)')
    
    # Performance & Technical SEO
    enable_compression = models.BooleanField(default=True, verbose_name='কম্প্রেশন সক্রিয়')
    enable_caching = models.BooleanField(default=True, verbose_name='ক্যাশিং সক্রিয়')
    enable_sitemap = models.BooleanField(default=True, verbose_name='সাইটম্যাপ সক্রিয়')
    enable_robots_txt = models.BooleanField(default=True, verbose_name='রোবটস.টেক্সট সক্রিয়')
    enable_schema_markup = models.BooleanField(default=True, verbose_name='স্কিমা মার্কআপ সক্রিয়')
    
    # Social Media Meta
    social_media_title = models.CharField(max_length=200, blank=True, verbose_name='সোশ্যাল মিডিয়া টাইটেল')
    social_media_description = models.TextField(blank=True, verbose_name='সোশ্যাল মিডিয়া ডেস্ক্রিপশন')
    
    # Advanced SEO Settings
    seo_author = models.CharField(max_length=100, blank=True, verbose_name='এসইও অথর')
    seo_geo_region = models.CharField(max_length=100, default='BD-DH', verbose_name='জিও রিজিয়ন')
    seo_geo_placename = models.CharField(max_length=100, default='Dhaka', verbose_name='জিও প্লেসনেম')
    seo_geo_position = models.CharField(max_length=100, blank=True, verbose_name='জিও পজিশন')
    seo_icbm = models.CharField(max_length=100, blank=True, verbose_name='ICBM কোঅর্ডিনেট')
    
    class Meta:
        verbose_name = "Store Settings"
        verbose_name_plural = "Store Settings"
    
    def __str__(self):
        return self.store_name
    
    def save(self, *args, **kwargs):
        if not self.pk and StoreSettings.objects.exists():
            existing = StoreSettings.objects.first()
            self.pk = existing.pk
        if not self.og_site_name:
            self.og_site_name = self.store_name
        super().save(*args, **kwargs)
        from django.core.cache import cache
        cache.delete(STORE_SETTINGS_CACHE_KEY)
    
    @classmethod
    def get_settings(cls):
        """Get or create store settings singleton (cached ~60s; save() clears it) (D5)."""
        from django.core.cache import cache
        obj = cache.get(STORE_SETTINGS_CACHE_KEY)
        if obj is None:
            try:
                obj = cls.objects.get(pk=1)
            except cls.DoesNotExist:
                obj = cls.objects.create(pk=1)
            cache.set(STORE_SETTINGS_CACHE_KEY, obj, 60)
        return obj
    
    def get_meta_title(self):
        if self.meta_title:
            return self.meta_title
        if self.store_name:
            return f"{self.store_name} - Premium Quality Products"
        return ''
    
    def get_meta_description(self):
        return self.meta_description or self.store_description
    
    def get_og_title(self):
        return self.og_title or self.get_meta_title()
    
    def get_og_description(self):
        return self.og_description or self.get_meta_description()
    
    def get_og_image_url(self):
        if self.og_image:
            return self.og_image.url
        elif self.logo:
            return self.logo.url
        return None
    
    def get_twitter_title(self):
        return self.twitter_title or self.get_meta_title()
    
    def get_twitter_description(self):
        return self.twitter_description or self.get_meta_description()
    
    def get_twitter_image_url(self):
        if self.twitter_image:
            return self.twitter_image.url
        elif self.og_image:
            return self.og_image.url
        elif self.logo:
            return self.logo.url
        return None
    
    def get_canonical_url(self):
        """Get canonical URL for the store"""
        return self.canonical_url or ""
    
    def get_robots_meta(self):
        parts = []
        if self.robots_index:
            parts.append('index')
        else:
            parts.append('noindex')
        
        if self.robots_follow:
            parts.append('follow')
        else:
            parts.append('nofollow')
        
        if self.robots_advanced:
            parts.append(self.robots_advanced)
        
        return ', '.join(parts)
    
    def get_organization_schema(self):
        if self.structured_data_organization:
            return self.structured_data_organization
        
        return {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": self.store_name,
            "url": self.canonical_url or "",
            "logo": self.get_og_image_url() or "",
            "contactPoint": {
                "@type": "ContactPoint",
                "telephone": self.contact_phone,
                "contactType": "customer service",
                "email": self.contact_email
            }
        }
    
    def get_website_schema(self):
        if self.structured_data_website:
            return self.structured_data_website
        
        return {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": self.store_name,
            "url": self.canonical_url or ""
        }


# ==================== সিগনাল ====================

@receiver(pre_save, sender=Order)
def store_order_previous_state(sender, instance, **kwargs):
    """Store previous order state for notification comparisons."""
    if instance.pk:
        try:
            old = Order.objects.get(pk=instance.pk)
            instance._previous_status = old.status
            instance._previous_rider_id = old.rider_id
        except Order.DoesNotExist:
            instance._previous_status = None
            instance._previous_rider_id = None
    else:
        instance._previous_status = None
        instance._previous_rider_id = None


@receiver(pre_save, sender=Order)
def auto_calculate_order_details(sender, instance, **kwargs):
    """
    Automatically calculate order details before saving:
    1. Calculate distance from shop to customer
    2. Calculate delivery charge based on distance and location
    3. Calculate total amount including items and delivery
    4. Set delivery fee
    """
    # Mark new orders as unviewed
    if not instance.pk:
        instance.is_viewed = False
    
    # Step 1: Calculate distance if coordinates are available
    if instance.customer_latitude and instance.customer_longitude:
        if instance.shop and instance.shop.latitude and instance.shop.longitude:
            if not instance.delivery_distance:
                calculated_distance = instance.calculate_distance()
                if calculated_distance:
                    instance.delivery_distance = calculated_distance
    
    # Step 2: Estimate delivery charge only for new orders created without one.
    # Existing orders keep their stored charge (0 may be a real free delivery).
    if not instance.pk and not instance.delivery_charge:
        try:
            instance.delivery_charge = instance.calculate_delivery_charge()
        except ValueError:
            # No GPS/distance yet: checkout applies the breakdown right after create.
            instance.delivery_charge = Decimal('0.00')
    
    # Step 3: Set delivery fee (same as delivery charge by default)
    if not instance.delivery_fee or instance.delivery_fee == 0:
        instance.delivery_fee = instance.delivery_charge


from django.db.models.signals import post_save

@receiver(post_save, sender=Order)
def auto_calculate_total_and_rider_earning(sender, instance, created, **kwargs):
    """
    After order is saved:
    1. Calculate total amount if items exist
    2. Create rider earning if order is delivered
    """
    # Calculate total amount if not set or if items changed
    if instance.items.exists():
        calculated_total = instance.calculate_total_amount()
        if instance.total_amount != calculated_total:
            # Update without triggering signal again
            Order.objects.filter(pk=instance.pk).update(total_amount=calculated_total)
    
    # Create rider earning when order is delivered
    if instance.status == 'delivered' and instance.rider and not instance.rider_earning_calculated:
        # Set actual delivery time if not set
        if not instance.actual_delivery_time:
            Order.objects.filter(pk=instance.pk).update(actual_delivery_time=timezone.now())
        
        # Create rider earning
        instance.create_rider_earning()


# ==================== চ্যাট ====================

class ShopConversation(TimeStampedModel):
    """Customer ↔ shop owner conversation thread."""
    shop = models.ForeignKey(
        Shop, on_delete=models.CASCADE, related_name='conversations', verbose_name="দোকান",
    )
    customer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='shop_conversations', verbose_name="ক্রেতা",
    )

    class Meta:
        verbose_name = "দোকান চ্যাট"
        verbose_name_plural = "দোকান চ্যাট সমূহ"
        ordering = ['-updated_at']
        unique_together = ['shop', 'customer']
        indexes = [
            models.Index(fields=['shop', '-updated_at']),
            models.Index(fields=['customer', '-updated_at']),
        ]

    def __str__(self):
        return f'{self.customer.email} ↔ {self.shop.name}'


class ChatMessage(TimeStampedModel):
    """Single chat message in a shop conversation."""
    conversation = models.ForeignKey(
        ShopConversation, on_delete=models.CASCADE, related_name='messages', verbose_name="কথোপকথন",
    )
    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='chat_messages', verbose_name="প্রেরক",
    )
    body = models.TextField(verbose_name="বার্তা")
    is_read = models.BooleanField(default=False, verbose_name="পড়া হয়েছে")

    class Meta:
        verbose_name = "চ্যাট বার্তা"
        verbose_name_plural = "চ্যাট বার্তা সমূহ"
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
        ]

    def __str__(self):
        return f'{self.sender.email}: {self.body[:40]}'


class DirectConversation(TimeStampedModel):
    """1:1 direct message thread between two users."""
    user_a = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='direct_conversations_a', verbose_name="User A",
    )
    user_b = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='direct_conversations_b', verbose_name="User B",
    )

    class Meta:
        verbose_name = "Direct Chat"
        verbose_name_plural = "Direct Chats"
        ordering = ['-updated_at']
        unique_together = ['user_a', 'user_b']
        indexes = [
            models.Index(fields=['user_a', '-updated_at']),
            models.Index(fields=['user_b', '-updated_at']),
        ]

    def __str__(self):
        return f'{self.user_a.email} ↔ {self.user_b.email}'

    @classmethod
    def between(cls, user1, user2):
        if user1.id == user2.id:
            raise ValueError('Cannot create a conversation with yourself')
        a, b = (user1, user2) if user1.id < user2.id else (user2, user1)
        conv, _ = cls.objects.get_or_create(user_a=a, user_b=b)
        return conv

    def involves(self, user):
        return user.id in (self.user_a_id, self.user_b_id)

    def other_user(self, user):
        return self.user_b if self.user_a_id == user.id else self.user_a


class DirectMessage(TimeStampedModel):
    """Message in a direct user-to-user conversation."""
    conversation = models.ForeignKey(
        DirectConversation, on_delete=models.CASCADE, related_name='messages', verbose_name="কথোপকথন",
    )
    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='direct_messages', verbose_name="প্রেরক",
    )
    body = models.TextField(verbose_name="বার্তা")
    is_read = models.BooleanField(default=False, verbose_name="পড়া হয়েছে")

    class Meta:
        verbose_name = "Direct Message"
        verbose_name_plural = "Direct Messages"
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
        ]

    def __str__(self):
        return f'{self.sender.email}: {self.body[:40]}'


# ==================== নোটিফিকেশন ====================

def order_link(order, role):
    """Where a notification about `order` should take `role` (shop/customer/rider) (M14).

    settings.NOTIFICATION_LINK_TARGET picks the frontend: 'spa' (live React site) or
    'django' (the template site). Change it there when the frontend moves.
    """
    from django.conf import settings
    if getattr(settings, 'NOTIFICATION_LINK_TARGET', 'spa') == 'django':
        links = {
            'shop': f'/shop-dashboard/orders/{order.id}/',
            'customer': '/my-orders/',
            'rider': f'/rider/orders/{order.id}/',
        }
    else:
        links = {
            'shop': f'/shop-portal/orders?highlight={order.id}',
            'customer': '/dashboard/orders',
            'rider': '/rider-portal/orders',
        }
    return links[role]


class Notification(TimeStampedModel):
    """নোটিফিকেশন সিস্টেম"""
    
    NOTIFICATION_TYPES = [
        ('new_order', 'নতুন অর্ডার'),
        ('order_confirmed', 'অর্ডার নিশ্চিত'),
        ('order_processing', 'অর্ডার প্রসেসিং'),
        ('order_shipped', 'অর্ডার শিপড'),
        ('order_delivered', 'অর্ডার ডেলিভারড'),
        ('order_cancelled', 'অর্ডার বাতিল'),
        ('rider_assigned', 'রাইডার নিয়োগ'),
        ('low_stock', 'স্টক কম'),
    ]
    
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', verbose_name="প্রাপক")
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES, verbose_name="ধরন")
    title = models.CharField(max_length=200, verbose_name="শিরোনাম")
    message = models.TextField(verbose_name="বার্তা")
    
    # Related objects
    order = models.ForeignKey('Order', on_delete=models.CASCADE, null=True, blank=True, related_name='notifications', verbose_name="অর্ডার")
    shop = models.ForeignKey('Shop', on_delete=models.CASCADE, null=True, blank=True, related_name='notifications', verbose_name="দোকান")
    
    # Status
    is_read = models.BooleanField(default=False, verbose_name="পড়া হয়েছে")
    read_at = models.DateTimeField(null=True, blank=True, verbose_name="পড়ার সময়")
    
    # Link
    link_url = models.CharField(max_length=500, blank=True, verbose_name="লিংক")
    
    class Meta:
        verbose_name = "নোটিফিকেশন"
        verbose_name_plural = "নোটিফিকেশন সমূহ"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.recipient.email} - {self.title}"
    
    def mark_as_read(self):
        """Mark notification as read"""
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])
    
    @classmethod
    def create_order_notification(cls, order, notification_type, recipient):
        """Create order-related notification"""
        if recipient == order.shop.owner:
            role = 'shop'
        elif order.rider_id and recipient == order.rider.user:
            role = 'rider'
        else:
            role = 'customer'
        link = order_link(order, role)
        
        type_messages = {
            'new_order': {
                'title': 'নতুন অর্ডার',
                'message': f'অর্ডার #{order.order_number} - ৳{order.total_amount}',
                'link': link
            },
            'order_confirmed': {
                'title': 'অর্ডার নিশ্চিত',
                'message': f'আপনার অর্ডার #{order.order_number} নিশ্চিত করা হয়েছে',
                'link': link
            },
            'order_processing': {
                'title': 'অর্ডার প্রসেসিং',
                'message': f'অর্ডার #{order.order_number} প্রসেস হচ্ছে',
                'link': link
            },
            'order_shipped': {
                'title': 'অর্ডার শিপড',
                'message': f'অর্ডার #{order.order_number} পাঠানো হয়েছে',
                'link': link
            },
            'order_delivered': {
                'title': 'অর্ডার ডেলিভারড',
                'message': f'অর্ডার #{order.order_number} ডেলিভার হয়েছে',
                'link': link
            },
            'order_cancelled': {
                'title': 'অর্ডার বাতিল',
                'message': f'অর্ডার #{order.order_number} বাতিল করা হয়েছে',
                'link': link
            },
            'rider_assigned': {
                'title': 'ডেলিভারি নিয়োগ',
                'message': f'অর্ডার #{order.order_number} আপনাকে নিয়োগ দেওয়া হয়েছে',
                'link': link
            },
        }
        
        data = type_messages.get(notification_type, {
            'title': 'নোটিফিকেশন',
            'message': f'অর্ডার #{order.order_number}',
            'link': '/'
        })
        
        return cls.objects.create(
            recipient=recipient,
            notification_type=notification_type,
            title=data['title'],
            message=data['message'],
            order=order,
            shop=order.shop,
            link_url=data['link']
        )


# Signal to create notifications when order is created/updated
@receiver(post_save, sender=Order)
def create_order_notifications(sender, instance, created, **kwargs):
    """Create notifications for order events"""
    
    # New order - notify shop owner and customer
    if created:
        # Notify shop owner
        Notification.create_order_notification(
            order=instance,
            notification_type='new_order',
            recipient=instance.shop.owner
        )
        
        # Notify customer if user exists
        if instance.user:
            Notification.create_order_notification(
                order=instance,
                notification_type='order_confirmed',
                recipient=instance.user
            )
    
    # Order status changed
    else:
        old_status = getattr(instance, '_previous_status', None)
        old_rider_id = getattr(instance, '_previous_rider_id', None)

        # Status changed - notify customer
        if old_status and old_status != instance.status and instance.user:
            status_notification_map = {
                'processing': 'order_processing',
                'shipped': 'order_shipped',
                'delivered': 'order_delivered',
                'cancelled': 'order_cancelled',
            }

            notif_type = status_notification_map.get(instance.status)
            if notif_type:
                Notification.create_order_notification(
                    order=instance,
                    notification_type=notif_type,
                    recipient=instance.user
                )

        # Rider assigned - notify rider
        if old_rider_id != instance.rider_id and instance.rider:
            Notification.create_order_notification(
                order=instance,
                notification_type='rider_assigned',
                recipient=instance.rider.user
            )
