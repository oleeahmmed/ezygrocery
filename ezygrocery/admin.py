from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import display
from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from .models import (
    User, Moholla, Shop, Category, MasterProduct, ShopProduct, MasterProductReview,
    Cart, CartItem, Customer, Rider, Order, OrderItem, RefundRequest,
    ShopSalesReport, RiderCashDeposit, RiderEarning, DeliveryZone, DistanceSlab, WeightSlab, SurgePolicy,
    Coupon, Promotion, HeroSlider, SearchQuery, SpecialOffer, StoreSettings, 
    ContactMessage, BlogPost, FAQ, SitemapConfig, Notification
)

# ==================== CUSTOM USER ADMIN ====================

@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    ordering = ['email']
    list_display = ['email', 'first_name', 'last_name', 'phone', 'is_staff', 'is_active', 'date_joined']
    search_fields = ['email', 'first_name', 'last_name', 'phone']
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        (_('Personal info'), {'fields': ('first_name', 'last_name', 'phone')}),
        (_('Permissions'), {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        (_('Important dates'), {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2', 'first_name', 'last_name', 'phone'),
        }),
    )

# ==================== FORM CLASSES WITH ENHANCED TEXTAREA ====================

# ProductAdminForm removed - using MasterProduct instead

class BlogPostAdminForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = '__all__'
        widgets = {
            'content': forms.Textarea(attrs={'rows': 15, 'cols': 80}),
            'excerpt': forms.Textarea(attrs={'rows': 3, 'cols': 80}),
        }

class StoreSettingsAdminForm(forms.ModelForm):
    class Meta:
        model = StoreSettings
        fields = '__all__'
        widgets = {
            'store_description': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
            'shipping_policy': forms.Textarea(attrs={'rows': 10, 'cols': 80}),
            'return_policy': forms.Textarea(attrs={'rows': 10, 'cols': 80}),
            'privacy_policy': forms.Textarea(attrs={'rows': 15, 'cols': 80}),
            'terms_conditions': forms.Textarea(attrs={'rows': 15, 'cols': 80}),
            'about_us': forms.Textarea(attrs={'rows': 10, 'cols': 80}),
            'refund_policy': forms.Textarea(attrs={'rows': 10, 'cols': 80}),
        }

class CategoryAdminForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
        }

class ShopAdminForm(forms.ModelForm):
    class Meta:
        model = Shop
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 8, 'cols': 80}),
            'about_text': forms.Textarea(attrs={'rows': 10, 'cols': 80}),
        }

class PromotionAdminForm(forms.ModelForm):
    class Meta:
        model = Promotion
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 6, 'cols': 80}),
        }

class HeroSliderAdminForm(forms.ModelForm):
    class Meta:
        model = HeroSlider
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'cols': 80}),
        }

class SpecialOfferAdminForm(forms.ModelForm):
    class Meta:
        model = SpecialOffer
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'cols': 80}),
        }

class FAQAdminForm(forms.ModelForm):
    class Meta:
        model = FAQ
        fields = '__all__'
        widgets = {
            'answer': forms.Textarea(attrs={'rows': 8, 'cols': 80}),
        }

class MohollaAdminForm(forms.ModelForm):
    class Meta:
        model = Moholla
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'cols': 80}),
        }

# ==================== INLINE ADMIN CLASSES ====================

class CartItemInline(TabularInline):
    model = CartItem
    extra = 0
    readonly_fields = ['total_price', 'product_name']
    fields = ['shop_product', 'product_name', 'quantity', 'total_price']
    
    def product_name(self, obj):
        return obj.shop_product.master_product.name if obj.shop_product else "-"
    product_name.short_description = 'পণ্যের নাম'
    
    def total_price(self, obj):
        return f"৳{obj.total_price}"
    total_price.short_description = 'মোট মূল্য'

class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['subtotal', 'product_name']
    fields = ['shop_product', 'product_name', 'quantity', 'price', 'subtotal']
    
    def product_name(self, obj):
        return obj.shop_product.master_product.name if obj.shop_product else "-"
    product_name.short_description = 'পণ্যের নাম'
    
    def subtotal(self, obj):
        return f"৳{obj.subtotal}"
    subtotal.short_description = 'সাবটোটাল'

# ProductInline and ProductReviewInline removed - using ShopProduct and MasterProductReview instead

# ==================== MAIN ADMIN CLASSES ====================

@admin.register(Moholla)
class MohollaAdmin(ModelAdmin):
    form = MohollaAdminForm
    list_display = ['name', 'area_code', 'is_active', 'shop_count', 'serial']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'area_code', 'description']
    list_editable = ['serial', 'is_active']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['created_at']
    
    fieldsets = (
        (_('Basic Information'), {
            'fields': (
                ('name', 'slug', 'area_code', 'serial'),
                ('is_active',),
                ('image',),
                ('description',),
            ),
            'classes': ['tab'],
        }),
        (_('SEO & Meta'), {
            'fields': (
                ('meta_title', 'og_title'),
                ('meta_description', 'og_description'),
                ('meta_keywords',),
                ('og_type', 'og_image', 'canonical_url'),
                ('robots_index', 'robots_follow'),
            ),
            'classes': ['tab'],
        }),
        (_('Timestamps'), {
            'fields': (
                ('created_at',),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='দোকান সংখ্যা')
    def shop_count(self, obj):
        return obj.shops.count()

@admin.register(Shop)
class ShopAdmin(ModelAdmin):
    form = ShopAdminForm
    list_display = ['name', 'moholla', 'owner', 'is_active', 'is_verified', 'has_location', 'total_products', 'total_orders']
    list_filter = ['moholla', 'is_active', 'is_verified', 'created_at']
    # Only verified shops are shown/sell on the site; only superusers may verify.
    actions = ['verify_shops', 'unverify_shops']

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            fields += ['is_verified', 'suspended_until', 'commission_rate']
        return fields

    @admin.action(description='✅ যাচাই করুন (সাইটে দেখাবে)')
    def verify_shops(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(request, 'Only admins can verify shops.', level='error')
            return
        self.message_user(request, f'{queryset.update(is_verified=True)} shops verified.')

    @admin.action(description='❌ যাচাই বাতিল (সাইট থেকে লুকাবে)')
    def unverify_shops(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(request, 'Only admins can unverify shops.', level='error')
            return
        self.message_user(request, f'{queryset.update(is_verified=False)} shops unverified.')
    search_fields = ['name', 'address', 'phone', 'email']
    readonly_fields = ['created_at', 'updated_at', 'total_sales_display']
    prepopulated_fields = {'slug': ('name',)}
    
    fieldsets = (
        (_('Basic Information'), {
            'fields': (
                ('name', 'slug', 'owner', 'serial'),
                ('moholla', 'phone', 'email'),
                ('is_active', 'is_verified'),
                ('logo', 'banner'),
                ('owner_photo',),
                ('gallery_image_1', 'gallery_image_2', 'gallery_image_3'),
                ('address', 'description', 'about_text'),
            ),
            'classes': ['tab'],
        }),
        (_('Location Information'), {
            'fields': (
                ('latitude', 'longitude'),
            ),
            'classes': ['tab'],
        }),
        (_('Business & SEO'), {
            'fields': (
                ('business_type', 'price_range'),
                ('opening_hours',),
                ('meta_title', 'og_title'),
                ('meta_description', 'og_description'),
                ('meta_keywords',),
                ('og_type', 'canonical_url'),
                ('robots_index', 'robots_follow'),
            ),
            'classes': ['tab'],
        }),
        (_('Statistics & Timestamps'), {
            'fields': (
                ('total_sales_display',),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='পণ্য সংখ্যা')
    def total_products(self, obj):
        if hasattr(obj, '_active_products'):
            return obj._active_products
        return obj.shop_products.filter(is_active=True).count()
    
    @display(description='অর্ডার সংখ্যা')
    def total_orders(self, obj):
        if hasattr(obj, '_order_count'):
            return obj._order_count
        return obj.orders.count()

    def get_queryset(self, request):
        # One query for the changelist counts instead of two per row (D6).
        from django.db.models import Count, Q
        return super().get_queryset(request).select_related('moholla', 'owner').annotate(
            _active_products=Count('shop_products', filter=Q(shop_products__is_active=True), distinct=True),
            _order_count=Count('orders', distinct=True),
        )
    
    @display(description='মোট বিক্রয়')
    def total_sales_display(self, obj):
        return f"৳{obj.total_sales()}"
    
    @display(description='Location', boolean=True)
    def has_location(self, obj):
        return bool(obj.latitude and obj.longitude)

@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    form = CategoryAdminForm
    list_display = ['name', 'parent', 'icon', 'serial', 'is_active', 'product_count', 'seo_status']
    list_filter = ['parent', 'is_active', 'created_at']
    search_fields = ['name', 'meta_title', 'meta_description']
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ['serial', 'is_active']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        (_('Basic Information'), {
            'fields': (
                ('name', 'slug', 'parent'),
                ('icon', 'serial', 'is_active'),
                ('image', 'image_url'),
                ('description',),
            ),
            'classes': ['tab'],
        }),
        (_('SEO & Meta'), {
            'fields': (
                ('meta_title', 'og_title'),
                ('meta_description', 'og_description'),
                ('meta_keywords',),
                ('og_type', 'canonical_url'),
                ('robots_index', 'robots_follow'),
            ),
            'classes': ['tab'],
        }),
        (_('Timestamps'), {
            'fields': (
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='পণ্য সংখ্যা')
    def product_count(self, obj):
        return obj.master_products.filter(is_active=True).count()
    
    @display(description='SEO স্ট্যাটাস')
    def seo_status(self, obj):
        if obj.meta_title and obj.meta_description:
            return '✅ সম্পূর্ণ'
        elif obj.meta_title or obj.meta_description:
            return '⚠️ আংশিক'
        return '❌ প্রয়োজন'

# ProductAdmin removed - using MasterProductAdmin and ShopProductAdmin instead

@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_display = ['user_or_session', 'total_items', 'total_price_display', 'created_at']
    readonly_fields = ['created_at', 'updated_at', 'total_price_display', 'total_items']
    inlines = [CartItemInline]
    
    fieldsets = (
        ('Cart Information', {
            'fields': (
                ('user', 'session_key'),
                ('total_items', 'total_price_display'),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='User/Session')
    def user_or_session(self, obj):
        if obj.user:
            return f"User: {obj.user.email}"
        return f"Session: {obj.session_key}"
    
    @display(description='Total Price')
    def total_price_display(self, obj):
        return f"৳{obj.total_price}"
    
    @display(description='Items Count')
    def total_items(self, obj):
        return obj.total_items

@admin.register(Customer)
class CustomerAdmin(ModelAdmin):
    list_display = ['user', 'default_moholla', 'phone', 'has_location', 'loyalty_points', 'total_orders', 'created_at']
    list_filter = ['default_moholla', 'gender', 'is_phone_verified', 'created_at']
    search_fields = ['user__email', 'user__first_name', 'phone', 'address']
    readonly_fields = ['created_at', 'updated_at', 'total_spent', 'loyalty_points']
    
    fieldsets = (
        ('User Information', {
            'fields': (
                ('user', 'phone', 'alt_phone'),
                ('gender', 'date_of_birth'),
                ('avatar',),
            ),
            'classes': ['tab'],
        }),
        ('Address & Location', {
            'fields': (
                ('default_moholla', 'city'),
                ('address', 'address_label'),
                ('postal_code',),
                ('latitude', 'longitude'),
            ),
            'classes': ['tab'],
        }),
        ('Preferences', {
            'fields': (
                ('preferred_payment',),
                ('notification_enabled', 'sms_enabled', 'email_enabled'),
            ),
            'classes': ['tab'],
        }),
        ('Stats & Verification', {
            'fields': (
                ('total_spent', 'loyalty_points'),
                ('is_phone_verified', 'is_email_verified'),
            ),
            'classes': ['tab'],
        }),
        ('Timestamps', {
            'fields': (
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='Total Orders')
    def total_orders(self, obj):
        return obj.total_orders()
    
    @display(description='Location', boolean=True)
    def has_location(self, obj):
        return bool(obj.latitude and obj.longitude)

@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = [
        'order_number', 'shop', 'customer_info', 'rider_info', 'delivery_distance_display',
        'total_amount_display', 'status', 'is_viewed_badge', 'created_at'
    ]
    list_filter = ['shop', 'status', 'is_viewed', 'delivery_location', 'rider', 'created_at']
    search_fields = ['order_number', 'full_name', 'email', 'phone']
    readonly_fields = [
        'order_number', 'created_at', 'updated_at', 
        'total_amount_display', 'customer_info_display', 'delivery_distance',
        'calculated_delivery_charge', 'rider_earning_display', 'rider_earning_calculated',
        'location_validation_status', 'items_total_display'
    ]
    list_editable = ['status']
    inlines = [OrderItemInline]
    actions = [
        'mark_as_viewed', 'mark_as_processing', 'mark_as_shipped', 'mark_as_delivered',
        'mark_as_cancelled', 'assign_rider', 'calculate_distance',
    ]

    def save_model(self, request, obj, form, change):
        """Status edits (form or list) go through the state machine (M16)."""
        from django.contrib import messages as admin_messages
        from ezygrocery.api.services.order_service import OrderService
        new_status = obj.status
        status_changed = change and 'status' in form.changed_data
        if status_changed:
            obj.status = form.initial.get('status', obj.status)
        super().save_model(request, obj, form, change)
        if status_changed:
            try:
                OrderService.change_status(
                    obj, new_status, by='admin' if request.user.is_superuser else 'shop',
                )
                obj.refresh_from_db()
            except ValueError as exc:
                self.message_user(request, f'{obj.order_number}: {exc}', level=admin_messages.ERROR)
    
    def get_queryset(self, request):
        """Filter orders by shop owner"""
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        # Show only orders from shops owned by this user
        return qs.filter(shop__owner=request.user)
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Filter shop dropdown to show only user's shops"""
        if db_field.name == "shop" and not request.user.is_superuser:
            kwargs["queryset"] = Shop.objects.filter(owner=request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    
    fieldsets = (
        ('Order Information', {
            'fields': (
                ('order_number', 'user', 'shop'),
                ('status', 'is_viewed'),
            ),
            'classes': ['tab'],
        }),
        ('Customer Details', {
            'fields': (
                ('full_name', 'email', 'phone'),
                ('delivery_location',),
                ('address', 'special_instructions'),
            ),
            'classes': ['tab'],
        }),
        ('Location & Distance', {
            'fields': (
                ('customer_latitude', 'customer_longitude'),
                ('delivery_distance', 'calculated_delivery_charge'),
                ('location_validation_status',),
            ),
            'classes': ['tab'],
        }),
        ('Delivery & Rider', {
            'fields': (
                ('rider', 'delivery_fee'),
                ('expected_delivery_time', 'actual_delivery_time'),
                ('rider_earning_calculated', 'rider_earning_display'),
            ),
            'classes': ['tab'],
        }),
        ('Payment & Charges', {
            'fields': (
                ('items_total_display', 'delivery_charge'),
                ('additional_charge', 'additional_charge_reason'),
                ('total_amount_display',),
                ('cancellation_reason',),
            ),
            'classes': ['tab'],
        }),
        ('Timestamps', {
            'fields': (
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='Customer')
    def customer_info(self, obj):
        return f"{obj.full_name} - {obj.phone}"
    
    @display(description='Customer Details')
    def customer_info_display(self, obj):
        return f"Name: {obj.full_name}\nEmail: {obj.email}\nPhone: {obj.phone}\nAddress: {obj.address}"
    
    @display(description='Rider')
    def rider_info(self, obj):
        if obj.rider:
            return format_html('<span style="color: #10b981;">✓ {}</span>', obj.rider.user.get_full_name() or obj.rider.user.email)
        return format_html('<span style="color: #ef4444;">{}</span>', 'Not Assigned')
    
    @display(description='Distance')
    def delivery_distance_display(self, obj):
        if obj.delivery_distance:
            return format_html('<span style="font-weight: bold;">{} KM</span>', obj.delivery_distance)
        return format_html('<span style="color: #9ca3af;">{}</span>', 'N/A')
    
    @display(description='Total Amount')
    def total_amount_display(self, obj):
        return f"৳{obj.total_amount}"
    
    @display(description='Calculated Charge')
    def calculated_delivery_charge(self, obj):
        charge = obj.calculate_delivery_charge()
        return format_html('<span style="color: #10b981; font-weight: bold;">৳{}</span>', charge)
    
    @display(description='Rider Earning')
    def rider_earning_display(self, obj):
        if obj.rider and obj.delivery_fee:
            earning = obj.calculate_rider_earning()
            return format_html('<span style="color: #10b981; font-weight: bold;">৳{}</span>', earning)
        return format_html('<span style="color: #9ca3af;">{}</span>', 'N/A')
    
    @display(description='Location Status')
    def location_validation_status(self, obj):
        errors = obj.validate_location_data()
        if not errors:
            return format_html(
                '<div style="color: #10b981; font-weight: bold;">✅ Valid</div>'
                '<div style="font-size: 11px; color: #6b7280;">Distance: {}</div>',
                obj.get_distance_display()
            )
        else:
            error_list = '<br>'.join([f'• {err}' for err in errors])
            return format_html(
                '<div style="color: #ef4444; font-weight: bold;">❌ Invalid</div>'
                '<div style="font-size: 11px; color: #ef4444;">{}</div>',
                error_list
            )
    
    @display(description='Items Total')
    def items_total_display(self, obj):
        total = obj.get_items_total()
        return format_html('<span style="font-weight: bold;">৳{}</span>', total)
    
    @display(description='Status')
    def is_viewed_badge(self, obj):
        if obj.is_viewed:
            return '✅ Viewed'
        return '🆕 New'
    
    @admin.action(description='Mark selected orders as viewed')
    def mark_as_viewed(self, request, queryset):
        updated = queryset.update(is_viewed=True)
        self.message_user(request, f'{updated} orders marked as viewed.')
    
    def _bulk_change_status(self, request, queryset, new_status):
        from ezygrocery.api.services.order_service import OrderService
        done, skipped = 0, []
        for order in queryset:
            try:
                OrderService.change_status(
                    order, new_status, by='admin' if request.user.is_superuser else 'shop',
                )
                done += 1
            except ValueError:
                skipped.append(order.order_number)
        self.message_user(request, f'{done} orders marked as {new_status}.')
        if skipped:
            self.message_user(
                request, f'Skipped (not allowed from current status): {", ".join(skipped)}',
                level='warning',
            )

    @admin.action(description='Mark selected orders as processing')
    def mark_as_processing(self, request, queryset):
        self._bulk_change_status(request, queryset, 'processing')
    
    @admin.action(description='Mark selected orders as shipped')
    def mark_as_shipped(self, request, queryset):
        self._bulk_change_status(request, queryset, 'shipped')

    @admin.action(description='Cancel selected orders (restock + return coupon)')
    def mark_as_cancelled(self, request, queryset):
        self._bulk_change_status(request, queryset, 'cancelled')

    @admin.action(description='Mark selected orders as delivered')
    def mark_as_delivered(self, request, queryset):
        # Rider earning is created by the Order post_save signal.
        self._bulk_change_status(request, queryset, 'delivered')
    
    @admin.action(description='Calculate distance for selected orders')
    def calculate_distance(self, request, queryset):
        updated = 0
        errors = 0
        for order in queryset:
            try:
                if order.recalculate_all():
                    updated += 1
            except Exception as e:
                errors += 1
        
        if updated > 0:
            self.message_user(request, f'✅ {updated} orders updated successfully.')
        if errors > 0:
            self.message_user(request, f'⚠️ {errors} orders failed to update.', level='warning')
    
    @admin.action(description='Assign rider to selected orders')
    def assign_rider(self, request, queryset):
        from django.shortcuts import render
        from django import forms
        
        class RiderAssignForm(forms.Form):
            rider = forms.ModelChoiceField(
                queryset=Rider.objects.filter(is_active=True),
                label="Select Rider"
            )
        
        if 'apply' in request.POST:
            form = RiderAssignForm(request.POST)
            if form.is_valid():
                rider = form.cleaned_data['rider']
                updated = queryset.update(rider=rider)
                self.message_user(request, f'{updated} orders assigned to {rider.user.get_full_name()}')
                return
        else:
            form = RiderAssignForm()
        
        context = {
            'form': form,
            'orders': queryset,
            'title': 'Assign Rider to Orders',
            'opts': self.model._meta,
        }
        return render(request, 'admin/assign_rider.html', context)

@admin.register(ShopSalesReport)
class ShopSalesReportAdmin(ModelAdmin):
    list_display = ['shop', 'date', 'total_orders', 'total_sales', 'total_items_sold']
    list_filter = ['shop', 'date']
    
    fieldsets = (
        ('Report Information', {
            'fields': (
                ('shop', 'date'),
                ('total_orders', 'total_sales', 'total_items_sold'),
            ),
            'classes': ['tab'],
        }),
    )

@admin.register(Coupon)
class CouponAdmin(ModelAdmin):
    list_display = [
        'code', 'discount_type', 'discount_value', 'minimum_amount',
        'is_valid', 'used_count', 'is_active', 'is_public'
    ]
    list_filter = ['discount_type', 'is_active', 'is_public', 'valid_from', 'valid_to']
    search_fields = ['code']
    list_editable = ['is_active', 'is_public']
    readonly_fields = ['used_count', 'validity_status']
    
    fieldsets = (
        ('Coupon Details', {
            'fields': (
                ('code', 'discount_type', 'is_active', 'is_public'),
                ('discount_value', 'minimum_amount', 'maximum_discount'),
                ('valid_from', 'valid_to', 'validity_status'),
                ('usage_limit', 'used_count'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='Valid', boolean=True)
    def is_valid(self, obj):
        return obj.is_valid()
    
    @display(description='Status')
    def validity_status(self, obj):
        now = timezone.now()
        if obj.valid_from <= now <= obj.valid_to:
            return '✅ Active'
        elif now < obj.valid_from:
            return '⏳ Upcoming'
        else:
            return '❌ Expired'

@admin.register(Promotion)
class PromotionAdmin(ModelAdmin):
    form = PromotionAdminForm
    list_display = [
        'title', 'image_preview', 'is_active', 'is_valid', 
        'start_date', 'end_date', 'serial'
    ]
    list_filter = ['is_active', 'start_date', 'end_date']
    search_fields = ['title', 'description']
    list_editable = ['serial', 'is_active']
    readonly_fields = ['validity_status']
    
    fieldsets = (
        ('Basic Information', {
            'fields': (
                ('title', 'link_url'),
                ('is_active', 'serial'),
                ('start_date', 'end_date', 'validity_status'),
                ('image',),
                ('description',),
            ),
            'classes': ['tab'],
        }),
        ('SEO Meta Tags', {
            'fields': (
                ('meta_title',),
                ('meta_description',),
                ('meta_keywords',),
            ),
            'classes': ['tab'],
        }),
        ('Open Graph Tags', {
            'fields': (
                ('og_title', 'og_type'),
                ('og_image',),
                ('og_description',),
            ),
            'classes': ['tab'],
        }),
        ('Twitter Card Tags', {
            'fields': (
                ('twitter_card', 'twitter_title'),
                ('twitter_image',),
                ('twitter_description',),
            ),
            'classes': ['tab'],
        }),
        ('Robots & Canonical', {
            'fields': (
                ('canonical_url',),
                ('robots_index', 'robots_follow'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='Image')
    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" width="50" height="50" style="object-fit: cover;" />', obj.image.url)
        return "-"
    
    @display(description='Valid', boolean=True)
    def is_valid(self, obj):
        return obj.is_valid()
    
    @display(description='Status')
    def validity_status(self, obj):
        now = timezone.now()
        if obj.is_valid():
            return '✅ Active'
        elif now < obj.start_date:
            return '⏳ Upcoming'
        else:
            return '❌ Expired'

@admin.register(HeroSlider)
class HeroSliderAdmin(ModelAdmin):
    form = HeroSliderAdminForm
    list_display = [
        'title', 'image_preview', 'is_active', 'serial', 
        'button_text', 'button_link'
    ]
    list_filter = ['is_active']
    search_fields = ['title', 'subtitle']
    list_editable = ['serial', 'is_active']
    
    fieldsets = (
        ('Slider Content', {
            'fields': (
                ('title', 'subtitle'),
                ('button_text', 'button_link'),
                ('is_active', 'serial'),
                ('image',),
                ('description',),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='Image')
    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" width="80" height="40" style="object-fit: cover;" />', obj.image.url)
        return "-"

@admin.register(SpecialOffer)
class SpecialOfferAdmin(ModelAdmin):
    form = SpecialOfferAdminForm
    list_display = [
        'title', 'discount_percentage', 'is_active', 
        'serial', 'created_at'
    ]
    list_filter = ['is_active', 'created_at']
    search_fields = ['title', 'subtitle']
    list_editable = ['discount_percentage', 'serial', 'is_active']
    readonly_fields = ['created_at']
    
    fieldsets = (
        ('Offer Details', {
            'fields': (
                ('title', 'subtitle'),
                ('discount_percentage', 'background_color'),
                ('button_text', 'button_link'),
                ('is_active', 'serial'),
                ('description',),
                ('created_at',),
            ),
            'classes': ['tab'],
        }),
    )

@admin.register(SearchQuery)
class SearchQueryAdmin(ModelAdmin):
    list_display = ['query', 'count', 'last_searched']
    list_filter = ['last_searched']
    search_fields = ['query']
    readonly_fields = ['count', 'last_searched']
    
    fieldsets = (
        ('Search Information', {
            'fields': (
                ('query', 'count', 'last_searched'),
            ),
            'classes': ['tab'],
        }),
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False

@admin.register(ContactMessage)
class ContactMessageAdmin(ModelAdmin):
    list_display = [
        'name', 'email', 'subject', 'is_read', 
        'replied', 'created_at'
    ]
    list_filter = ['is_read', 'replied', 'created_at']
    search_fields = ['name', 'email', 'subject', 'message']
    readonly_fields = ['created_at', 'message_info']
    list_editable = ['is_read', 'replied']
    actions = ['mark_as_read', 'mark_as_replied']
    
    fieldsets = (
        ('Contact Information', {
            'fields': (
                ('name', 'email', 'phone'),
                ('subject',),
                ('message_info',),
                ('is_read', 'replied'),
                ('created_at',),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='Message Details')
    def message_info(self, obj):
        return format_html(
            '<div style="background: #f5f5f5; padding: 10px; border-radius: 5px; margin: 10px 0;">'
            '<strong>Message:</strong><br>{}'
            '</div>'
            '<div><strong>Received:</strong> {}</div>',
            obj.message, obj.created_at.strftime("%Y-%m-%d %I:%M %p")
        )
    
    @admin.action(description='Mark selected messages as read')
    def mark_as_read(self, request, queryset):
        updated = queryset.update(is_read=True)
        self.message_user(request, f'{updated} messages marked as read.')
    
    @admin.action(description='Mark selected messages as replied')
    def mark_as_replied(self, request, queryset):
        updated = queryset.update(replied=True)
        self.message_user(request, f'{updated} messages marked as replied.')

@admin.register(BlogPost)
class BlogPostAdmin(ModelAdmin):
    form = BlogPostAdminForm
    list_display = ['title', 'author', 'is_published', 'published_at', 'view_count']
    list_filter = ['is_published', 'category', 'published_at', 'created_at']
    search_fields = ['title', 'content', 'excerpt']
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ['created_at', 'updated_at', 'view_count']
    
    fieldsets = (
        ('Blog Content', {
            'fields': (
                ('title', 'slug'),
                ('author', 'category', 'tags'),
                ('is_published', 'published_at', 'view_count'),
                ('featured_image',),
                ('excerpt',),
                ('content',),
            ),
            'classes': ['tab'],
        }),
        ('SEO Meta Tags', {
            'fields': (
                ('meta_title',),
                ('meta_description',),
                ('meta_keywords',),
            ),
            'classes': ['tab'],
        }),
        ('Open Graph Tags', {
            'fields': (
                ('og_title', 'og_type'),
                ('og_image',),
                ('og_description',),
            ),
            'classes': ['tab'],
        }),
        ('Twitter Card Tags', {
            'fields': (
                ('twitter_card', 'twitter_title'),
                ('twitter_image',),
                ('twitter_description',),
            ),
            'classes': ['tab'],
        }),
        ('Robots & Canonical', {
            'fields': (
                ('canonical_url',),
                ('robots_index', 'robots_follow'),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )

@admin.register(FAQ)
class FAQAdmin(ModelAdmin):
    form = FAQAdminForm
    list_display = ['question', 'category', 'is_active', 'serial']
    list_filter = ['category', 'is_active', 'created_at']
    search_fields = ['question', 'answer']
    list_editable = ['serial', 'is_active']
    
    fieldsets = (
        ('FAQ Content', {
            'fields': (
                ('category', 'is_active', 'serial'),
                ('question',),
                ('answer',),
                ('created_at',),
            ),
            'classes': ['tab'],
        }),
    )

# ProductReviewAdmin removed - using MasterProductReviewAdmin instead

@admin.register(SitemapConfig)
class SitemapConfigAdmin(ModelAdmin):
    list_display = ['__str__']
    
    fieldsets = (
        ('Sitemap Configuration', {
            'fields': (
                ('include_products', 'include_categories', 'include_shops'),
                ('include_mohollas', 'include_blog_posts'),
                ('products_priority', 'categories_priority', 'shops_priority'),
                ('products_changefreq',),
            ),
            'classes': ['tab'],
        }),
    )
    
    def has_add_permission(self, request):
        return not SitemapConfig.objects.exists()
    
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(StoreSettings)
class StoreSettingsAdmin(ModelAdmin):
    form = StoreSettingsAdminForm
    list_display = ['store_name', 'contact_phone', 'contact_email', 'updated_at']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Store Basic Information', {
            'fields': (
                ('store_name', 'contact_email', 'contact_phone'),
                ('logo', 'logo_dark', 'favicon'),
                'address',
                'store_description',
            ),
            'classes': ['tab'],
        }),
        ('Social Media', {
            'fields': (
                ('facebook_url', 'twitter_url', 'instagram_url'),
                ('linkedin_url', 'youtube_url', 'whatsapp_number'),
            ),
            'classes': ['tab'],
        }),
        ('Store Configuration', {
            'fields': (
                ('currency', 'currency_symbol', 'maintenance_mode'),
                ('base_delivery_charge', 'per_km_charge', 'free_distance_km'),
                'minimum_order_amount',
            ),
            'classes': ['tab'],
        }),
        ('Store Policies', {
            'fields': (
                'shipping_policy',
                'return_policy',
                'privacy_policy',
                'terms_conditions',
                'about_us',
                'refund_policy',
            ),
            'classes': ['tab'],
        }),
        ('SEO Meta Tags', {
            'fields': (
                'meta_title',
                'meta_description',
                'meta_keywords',
                ('canonical_url', 'robots_advanced'),
                ('robots_index', 'robots_follow'),
            ),
            'classes': ['tab'],
        }),
        ('Open Graph Tags', {
            'fields': (
                ('og_title', 'og_type', 'og_site_name'),
                'social_media_title',
                'og_description',
                'social_media_description',
                'og_image',
            ),
            'classes': ['tab'],
        }),
        ('Twitter Card Tags', {
            'fields': (
                ('twitter_card', 'twitter_site', 'twitter_creator'),
                'twitter_title',
                'twitter_description',
                'twitter_image',
            ),
            'classes': ['tab'],
        }),
        ('Facebook Pixel & Analytics', {
            'fields': (
                ('facebook_pixel_id', 'facebook_app_id'),
                ('facebook_pixel_enabled', 'facebook_pixel_debug'),
                'facebook_page_url',
            ),
            'classes': ['tab'],
        }),
        ('Google Analytics & GTM', {
            'fields': (
                ('google_analytics_id', 'google_analytics_4_id'),
                'google_analytics_enabled',
                'google_tag_manager_id',
                'google_tag_manager_enabled',
            ),
            'classes': ['tab'],
        }),
        ('Site Verification', {
            'fields': (
                ('google_site_verification', 'bing_site_verification'),
                ('yandex_verification', 'baidu_verification'),
            ),
            'classes': ['tab'],
        }),
        ('Structured Data', {
            'fields': (
                'structured_data_organization',
                'structured_data_website',
                'structured_data_breadcrumb',
            ),
            'classes': ['tab'],
        }),
        ('Performance & Technical SEO', {
            'fields': (
                ('enable_compression', 'enable_caching', 'enable_sitemap'),
                ('enable_robots_txt', 'enable_schema_markup'),
            ),
            'classes': ['tab'],
        }),
        ('Advanced SEO', {
            'fields': (
                ('seo_author', 'seo_geo_region'),
                'seo_geo_placename',
                ('seo_geo_position', 'seo_icbm'),
            ),
            'classes': ['tab'],
        }),
        ('Status Overview', {
            'fields': (
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='SEO Status')
    def seo_status(self, obj):
        if not obj:
            return '-'
        status = []
        if obj.meta_title:
            status.append('✅ Meta Title')
        else:
            status.append('❌ Meta Title')
        
        if obj.meta_description:
            status.append('✅ Meta Description')
        else:
            status.append('❌ Meta Description')
        
        if obj.meta_keywords:
            status.append('✅ Meta Keywords')
        else:
            status.append('⚠️ Meta Keywords')
        
        status_html = '<br>'.join(status)
        return format_html('{0}', mark_safe(status_html))
    
    @display(description='Tracking Status')
    def tracking_status(self, obj):
        if not obj:
            return '-'
        status = []
        if obj.facebook_pixel_enabled and obj.facebook_pixel_id:
            status.append('✅ Facebook Pixel')
        else:
            status.append('❌ Facebook Pixel')
        
        if obj.google_analytics_enabled and obj.google_analytics_id:
            status.append('✅ Google Analytics')
        else:
            status.append('❌ Google Analytics')
        
        status_html = '<br>'.join(status)
        return format_html('{0}', mark_safe(status_html))
    
    # Add status methods to list_display
    list_display = ['store_name', 'contact_phone', 'contact_email', 'seo_status', 'tracking_status', 'updated_at']
    def has_add_permission(self, request):
        return not StoreSettings.objects.exists()
    
    def has_delete_permission(self, request, obj=None):
        return False


# ==================== নতুন Master Product System Admin ====================

# Forms
class MasterProductAdminForm(forms.ModelForm):
    class Meta:
        model = MasterProduct
        fields = '__all__'
        widgets = {
            'description': forms.Textarea(attrs={'rows': 8}),
            'short_description': forms.Textarea(attrs={'rows': 3}),
            'features': forms.Textarea(attrs={'rows': 6}),
        }

class ShopProductAdminForm(forms.ModelForm):
    class Meta:
        model = ShopProduct
        fields = '__all__'
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

class BulkAddProductsForm(forms.Form):
    shop = forms.ModelChoiceField(
        queryset=Shop.objects.filter(is_active=True),
        label="দোকান নির্বাচন করুন"
    )
    products = forms.ModelMultipleChoiceField(
        queryset=MasterProduct.objects.filter(is_active=True),
        label="পণ্য নির্বাচন করুন (একাধিক)",
        help_text="Ctrl/Cmd চেপে একাধিক পণ্য নির্বাচন করুন"
    )
    cost_price = forms.DecimalField(label="ক্রয় মূল্য", required=False)
    selling_price = forms.DecimalField(label="বিক্রয় মূল্য", required=False)
    stock = forms.IntegerField(label="স্টক", initial=10)
    use_mrp = forms.BooleanField(label="MRP ব্যবহার করুন", initial=True, required=False)

# Inlines
class MasterProductReviewInline(TabularInline):
    model = MasterProductReview
    extra = 0
    readonly_fields = ['user', 'rating', 'created_at']
    fields = ['user', 'rating', 'title', 'is_approved', 'created_at']

# Master Product Admin
@admin.register(MasterProduct)
class MasterProductAdmin(ModelAdmin):
    form = MasterProductAdminForm
    list_display = ['display_image', 'name', 'sku', 'category', 'brand', 'sale_mode', 'mrp', 'total_shops', 'price_range', 'is_active']
    list_filter = ['category', 'brand', 'sale_mode', 'is_active', 'created_at']
    search_fields = ['name', 'name_bn', 'sku', 'barcode', 'brand']
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ['is_active']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [MasterProductReviewInline]
    
    def has_add_permission(self, request):
        """Only superusers can add master products"""
        return request.user.is_superuser
    
    def has_change_permission(self, request, obj=None):
        """Only superusers can edit master products"""
        return request.user.is_superuser
    
    def has_delete_permission(self, request, obj=None):
        """Only superusers can delete master products"""
        return request.user.is_superuser
    
    fieldsets = (
        ('মূল তথ্য', {
            'fields': (
                ('name', 'name_bn', 'slug'),
                ('sku', 'barcode', 'category', 'is_active'),
                ('brand', 'model_number', 'mrp'),
                ('image', 'image_2', 'image_3'),
                ('short_description',),
                ('description',),
            ),
            'classes': ['tab'],
        }),
        ('পণ্যের বিবরণ', {
            'fields': (
                ('sale_mode', 'weight', 'weight_kg'),
                ('min_order_qty', 'qty_step'),
                ('dimensions',),
                ('gtin', 'mpn'),
                ('features',),
            ),
            'classes': ['tab'],
        }),
        ('SEO সেটিংস', {
            'fields': (
                ('meta_title', 'og_title'),
                ('meta_description', 'og_description'),
                ('meta_keywords',),
                ('og_image', 'canonical_url'),
                ('robots_index', 'robots_follow'),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description="ছবি")
    def display_image(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width: 60px; height: 60px; object-fit: cover; border-radius: 8px;" />', obj.image.url)
        return "No image"
    
    @display(description="দোকান সংখ্যা")
    def total_shops(self, obj):
        count = obj.total_shops_selling()
        return format_html('<span style="font-weight: bold; color: #10b981;">{}</span>', count)
    
    @display(description="মূল্য পরিসীমা")
    def price_range(self, obj):
        lowest = obj.lowest_price()
        highest = obj.highest_price()
        if lowest and highest:
            if lowest == highest:
                return format_html('<span style="font-weight: bold;">৳{}</span>', lowest)
            return format_html('<span style="color: #10b981;">৳{}</span> - <span style="color: #ef4444;">৳{}</span>', lowest, highest)
        return "N/A"

# Shop Product Admin
@admin.register(ShopProduct)
class ShopProductAdmin(ModelAdmin):
    form = ShopProductAdminForm
    list_display = ['display_image', 'product_name', 'shop_name', 'sku_display', 'stock_status', 'price_display', 'profit_display', 'is_active']
    list_filter = ['shop', 'master_product__category', 'is_active', 'is_featured', 'created_at']
    search_fields = ['master_product__name', 'master_product__sku', 'shop_sku', 'shop__name']
    list_editable = ['is_active']
    readonly_fields = ['created_at', 'updated_at']
    
    def get_queryset(self, request):
        """Filter products by shop owner"""
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        # Show only products from shops owned by this user
        return qs.filter(shop__owner=request.user)
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """Filter shop dropdown to show only user's shops"""
        if db_field.name == "shop" and not request.user.is_superuser:
            kwargs["queryset"] = Shop.objects.filter(owner=request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    
    fieldsets = (
        ('দোকান ও পণ্য', {
            'fields': (
                ('shop', 'master_product'),
                ('shop_sku', 'is_active', 'is_featured'),
                ('cost_price', 'selling_price', 'discount_price'),
                ('stock', 'low_stock_alert'),
                ('location_in_shop',),
                ('notes',),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description="ছবি")
    def display_image(self, obj):
        if obj.master_product.image:
            return format_html('<img src="{}" style="width: 50px; height: 50px; object-fit: cover; border-radius: 8px;" />', obj.master_product.image.url)
        return "No image"
    
    @display(description="পণ্যের নাম")
    def product_name(self, obj):
        return obj.master_product.name
    
    @display(description="দোকান")
    def shop_name(self, obj):
        return obj.shop.name
    
    @display(description="SKU")
    def sku_display(self, obj):
        if obj.shop_sku:
            return format_html('<strong>Master:</strong> {}<br><strong>Shop:</strong> {}', obj.master_product.sku, obj.shop_sku)
        return obj.master_product.sku
    
    @display(description="স্টক")
    def stock_status(self, obj):
        if obj.is_out_of_stock:
            return format_html('<span style="color: #ef4444; font-weight: bold;">স্টক শেষ</span>')
        elif obj.is_low_stock:
            return format_html('<span style="color: #f59e0b; font-weight: bold;">{} (কম)</span>', obj.stock)
        else:
            return format_html('<span style="color: #10b981; font-weight: bold;">{}</span>', obj.stock)
    
    @display(description="মূল্য")
    def price_display(self, obj):
        if obj.is_on_sale:
            return format_html(
                '<span style="color: #ef4444; font-weight: bold;">৳{}</span><br>'
                '<span style="color: #6b7280; text-decoration: line-through; font-size: 11px;">৳{}</span>',
                obj.discount_price, obj.selling_price
            )
        return format_html('<span style="font-weight: bold;">৳{}</span>', obj.selling_price)
    
    @display(description="লাভ")
    def profit_display(self, obj):
        profit = obj.profit_margin
        if profit > 0:
            return format_html('<span style="color: #10b981; font-weight: bold;">৳{}</span>', f'{profit:.2f}')
        elif profit < 0:
            return format_html('<span style="color: #ef4444; font-weight: bold;">৳{}</span>', f'{profit:.2f}')
        return format_html('<span>৳0.00</span>')
    
    def get_urls(self):
        urls = super().get_urls()
        from django.urls import path
        custom_urls = [
            path('bulk-add/', self.admin_site.admin_view(self.bulk_add_products), name='ezygrocery_shopproduct_bulk_add'),
        ]
        return custom_urls + urls
    
    def bulk_add_products(self, request):
        from django.shortcuts import render, redirect
        from django.contrib import messages
        
        if request.method == 'POST':
            form = BulkAddProductsForm(request.POST)
            if form.is_valid():
                shop = form.cleaned_data['shop']
                products = form.cleaned_data['products']
                cost_price = form.cleaned_data.get('cost_price')
                selling_price = form.cleaned_data.get('selling_price')
                stock = form.cleaned_data['stock']
                use_mrp = form.cleaned_data['use_mrp']
                
                added_count = 0
                skipped_count = 0
                
                for product in products:
                    if ShopProduct.objects.filter(shop=shop, master_product=product).exists():
                        skipped_count += 1
                        continue
                    
                    if use_mrp:
                        final_selling_price = product.mrp
                        final_cost_price = cost_price or (product.mrp * 0.7)
                    else:
                        final_selling_price = selling_price or product.mrp
                        final_cost_price = cost_price or (final_selling_price * 0.7)
                    
                    ShopProduct.objects.create(
                        shop=shop,
                        master_product=product,
                        cost_price=final_cost_price,
                        selling_price=final_selling_price,
                        stock=stock,
                        is_active=True
                    )
                    added_count += 1
                
                messages.success(request, f'✅ {added_count}টি পণ্য সফলভাবে যোগ হয়েছে! {skipped_count}টি পণ্য ইতিমধ্যে ছিল।')
                return redirect('admin:ezygrocery_shopproduct_changelist')
        else:
            form = BulkAddProductsForm()
        
        context = {
            'form': form,
            'title': 'দোকানে একসাথে পণ্য যোগ করুন',
            'opts': self.model._meta,
        }
        return render(request, 'admin/bulk_add_products.html', context)

# Master Product Review Admin
@admin.register(MasterProductReview)
class MasterProductReviewAdmin(ModelAdmin):
    list_display = ['product_name', 'user', 'shop_name', 'rating', 'is_approved', 'is_verified_purchase', 'created_at']
    list_filter = ['rating', 'is_approved', 'is_verified_purchase', 'created_at']
    search_fields = ['master_product__name', 'user__email', 'title', 'comment']
    list_editable = ['is_approved']
    readonly_fields = ['created_at']
    
    fieldsets = (
        ('রিভিউ বিবরণ', {
            'fields': (
                ('master_product', 'user', 'shop'),
                ('rating', 'title'),
                ('is_approved', 'is_verified_purchase'),
                ('comment',),
                ('created_at',),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description="পণ্য")
    def product_name(self, obj):
        return obj.master_product.name
    
    @display(description="দোকান")
    def shop_name(self, obj):
        return obj.shop.name if obj.shop else "N/A"


# ==================== CART ITEM ADMIN ====================
@admin.register(CartItem)
class CartItemAdmin(ModelAdmin):
    list_display = ['cart', 'product_name', 'quantity', 'total_price_display']
    list_filter = ['cart__user']
    search_fields = ['shop_product__master_product__name', 'cart__user__email']
    readonly_fields = ['total_price_display']
    
    fieldsets = (
        ('Cart Item Details', {
            'fields': (
                ('cart', 'shop_product', 'quantity', 'total_price_display'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description="Product")
    def product_name(self, obj):
        return obj.shop_product.master_product.name
    
    @display(description="Total Price")
    def total_price_display(self, obj):
        return f"৳{obj.total_price}"


# ==================== RIDER ADMIN ====================
@admin.register(Rider)
class RiderAdmin(ModelAdmin):
    list_display = ['user', 'nid', 'phone', 'is_active', 'rating', 'total_deliveries', 'on_time_rate']
    list_filter = ['is_active', 'police_verification', 'service_mohollas', 'created_at']
    search_fields = ['user__email', 'nid', 'phone', 'driving_license']
    filter_horizontal = ['service_mohollas']
    list_editable = ['is_active']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': (
                ('user', 'phone'),
                ('nid', 'driving_license', 'bike_registration'),
                ('police_verification', 'is_active'),
                'service_mohollas',
                ('rating', 'total_deliveries', 'on_time_rate'),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )


# ==================== ORDER ITEM ADMIN ====================
@admin.register(OrderItem)
class OrderItemAdmin(ModelAdmin):
    list_display = ['order', 'product_name', 'quantity', 'price', 'subtotal_display']
    list_filter = ['order__status', 'order__created_at']
    search_fields = ['order__order_number', 'shop_product__master_product__name']
    readonly_fields = ['subtotal_display']
    
    fieldsets = (
        ('Order Item Details', {
            'fields': (
                ('order', 'shop_product', 'quantity', 'price'),
                ('subtotal_display',),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description="Product")
    def product_name(self, obj):
        return obj.shop_product.master_product.name
    
    @display(description="Subtotal")
    def subtotal_display(self, obj):
        return f"৳{obj.subtotal}"


# ==================== REFUND REQUEST ADMIN ====================
@admin.register(RefundRequest)
class RefundRequestAdmin(ModelAdmin):
    list_display = ['order', 'requested_by', 'reason', 'amount', 'is_approved', 'created_at']
    list_filter = ['is_approved', 'reason', 'created_at']
    search_fields = ['order__order_number', 'requested_by__email']
    list_editable = ['is_approved']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Refund Details', {
            'fields': (
                ('order', 'requested_by', 'reason'),
                ('amount', 'is_approved', 'processed_at'),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )


# ==================== RIDER CASH DEPOSIT ADMIN ====================
@admin.register(RiderCashDeposit)
class RiderCashDepositAdmin(ModelAdmin):
    list_display = ['rider', 'date', 'total_collected', 'deposited_amount', 'discrepancy', 'verified']
    list_filter = ['verified', 'date', 'created_at']
    search_fields = ['rider__user__email']
    list_editable = ['verified']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Deposit Details', {
            'fields': (
                ('rider', 'date', 'deposited_at'),
                ('total_collected', 'deposited_amount', 'discrepancy'),
                ('verified',),
                ('created_at', 'updated_at'),
            ),
            'classes': ['tab'],
        }),
    )


# ==================== RIDER EARNING ADMIN ====================
@admin.register(RiderEarning)
class RiderEarningAdmin(ModelAdmin):
    list_display = ['rider', 'order', 'base_payout', 'distance_bonus', 'surge_bonus', 'incentive', 'total', 'date']
    list_filter = ['date']
    search_fields = ['rider__user__email', 'order__order_number']
    
    fieldsets = (
        ('Earning Details', {
            'fields': (
                ('rider', 'order', 'date'),
                ('base_payout', 'distance_bonus', 'surge_bonus'),
                ('incentive', 'total'),
            ),
            'classes': ['tab'],
        }),
    )


# ==================== DELIVERY ZONE ADMIN ====================
@admin.register(DeliveryZone)
class DeliveryZoneAdmin(ModelAdmin):
    list_display = ['name', 'base_fare']
    search_fields = ['name']
    
    fieldsets = (
        ('Zone Details', {
            'fields': (
                ('name', 'base_fare'),
            ),
            'classes': ['tab'],
        }),
    )


# ==================== DISTANCE SLAB ADMIN ====================
@admin.register(DistanceSlab)
class DistanceSlabAdmin(ModelAdmin):
    list_display = ['serial', 'name', 'min_distance', 'max_distance', 'delivery_charge', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name']
    list_editable = ['is_active']
    list_display_links = ['name']
    ordering = ['serial', 'min_distance']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'serial', 'is_active')
        }),
        ('Distance Range', {
            'fields': ('min_distance', 'max_distance'),
            'description': 'Set distance range in kilometers. Use 999 for unlimited max distance.'
        }),
        ('Pricing', {
            'fields': ('delivery_charge',),
            'description': 'Fixed delivery charge for this distance range'
        }),
    )


@admin.register(WeightSlab)
class WeightSlabAdmin(ModelAdmin):
    list_display = ['serial', 'name', 'min_weight_kg', 'max_weight_kg', 'surcharge', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name']
    list_editable = ['is_active']
    list_display_links = ['name']
    ordering = ['serial', 'min_weight_kg']

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'serial', 'is_active'),
        }),
        ('Weight Range (kg)', {
            'fields': ('min_weight_kg', 'max_weight_kg'),
            'description': 'Use 999 for unlimited max weight.',
        }),
        ('Pricing', {
            'fields': ('surcharge',),
            'description': 'Fixed surcharge for this weight range',
        }),
    )


# ==================== SURGE POLICY ADMIN ====================
@admin.register(SurgePolicy)
class SurgePolicyAdmin(ModelAdmin):
    list_display = ['surge_type', 'min_amount', 'max_amount', 'is_active']
    list_filter = ['surge_type', 'is_active']
    list_editable = ['is_active']
    
    fieldsets = (
        ('Surge Policy', {
            'fields': (
                ('surge_type', 'is_active'),
                ('min_amount', 'max_amount'),
            ),
            'classes': ['tab'],
        }),
    )


# ==================== NOTIFICATION ADMIN ====================
@admin.register(Notification)
class NotificationAdmin(ModelAdmin):
    list_display = ['recipient', 'notification_type', 'title', 'is_read_badge', 'order_link', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['recipient__email', 'title', 'message']
    readonly_fields = ['created_at', 'read_at']
    list_editable = []
    actions = ['mark_as_read', 'mark_as_unread']
    
    def get_queryset(self, request):
        """Filter notifications by user"""
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        # Show only notifications for this user
        return qs.filter(recipient=request.user)
    
    fieldsets = (
        ('নোটিফিকেশন তথ্য', {
            'fields': (
                ('recipient', 'notification_type'),
                ('title', 'is_read'),
                ('message',),
                ('order', 'shop'),
                ('link_url',),
                ('created_at', 'read_at'),
            ),
            'classes': ['tab'],
        }),
    )
    
    @display(description='স্ট্যাটাস')
    def is_read_badge(self, obj):
        if obj.is_read:
            return format_html('<span style="color: #10b981;">✓ পড়া হয়েছে</span>')
        return format_html('<span style="color: #ef4444; font-weight: bold;">🆕 নতুন</span>')
    
    @display(description='অর্ডার')
    def order_link(self, obj):
        if obj and obj.order:
            url = f'/admin/ezygrocery/order/{obj.order.id}/change/'
            order_num = obj.order.order_number
            return format_html('<a href="{0}" target="_blank">#{1}</a>', url, order_num)
        return '-'
    
    @admin.action(description='পড়া হিসেবে চিহ্নিত করুন')
    def mark_as_read(self, request, queryset):
        updated = queryset.update(is_read=True, read_at=timezone.now())
        self.message_user(request, f'{updated}টি নোটিফিকেশন পড়া হিসেবে চিহ্নিত করা হয়েছে')
    
    @admin.action(description='অপঠিত হিসেবে চিহ্নিত করুন')
    def mark_as_unread(self, request, queryset):
        updated = queryset.update(is_read=False, read_at=None)
        self.message_user(request, f'{updated}টি নোটিফিকেশন অপঠিত হিসেবে চিহ্নিত করা হয়েছে')
