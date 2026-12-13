# EzyGrocery — known problems (audit 2026-12-12)

Read this before touching code. Tick `[x]` when fixed and note the test that proves it.
Severity: 🔴 critical (money / data leak / crash) · 🟠 high (multi-shop correctness) · 🟡 medium · ⚪ cleanup.

## 🔴 Critical

C1–C8 fixed 2026-12-12; regression tests: `ezygrocery.tests.AuditFixTests`. C5 also: template register/login now email-or-phone (User has no username). C7: DEBUG defaults False; prod needs `DJANGO_SECRET_KEY` env. C8: new `Coupon.is_public` (migration 0022 keeps old coupons public).

- [x] **C1 — Coupon discount silently removed from every order.** `post_save` signal `auto_calculate_total_and_rider_earning` (`models.py` ~1793) overwrites `total_amount` with `Order.calculate_total_amount()` (`models.py:955`), which ignores `discount_amount`. Customer is charged full price; Payment.amount (created before) disagrees with Order.total_amount.
  Fix: include `- discount_amount` in `calculate_total_amount`, or drop the post_save total recalculation (checkout already computes it).
- [x] **C2 — Free / zero delivery is always recalculated.** `pre_save` `auto_calculate_order_details` (`models.py:1762`) recalculates delivery when `delivery_charge == 0`, and raises `ValueError` when the order has no GPS → any save of such an order crashes (admin edits, status updates). This is why `RiderAssignmentTests.test_shop_cannot_assign_other_shops_order` fails.
  Fix: only compute on create when not already set by checkout (use a flag, not `== 0`); never raise from a signal.
- [x] **C3 — Anyone can view any order (name, phone, address).** `order_success_view` (`frontend_views.py:957`) has no ownership check; order numbers are `ORD` + 8 random digits (guessable).
  Fix: require `order.user == request.user` (or staff), like `order_invoice_view`.
- [x] **C4 — Public API leaks shop cost price & profit.** `ShopProductSerializer` (`api/serializers/common.py:217`, fields line ~246) includes `cost_price`, `profit_margin`, `profit_percentage`, and is used by public endpoints (`api/views/public.py:86,183,205,227`).
  Fix: separate `PublicShopProductSerializer` without those fields; keep the full one for shop owners.
- [x] **C5 — Template registration/login is broken.** `frontend_views.py:8` and `forms.py:6` import `django.contrib.auth.models.User`, but `AUTH_USER_MODEL = 'ezygrocery.User'` → `User.objects` raises "Manager isn't available; auth.User has been swapped". Use `get_user_model()`.
- [x] **C6 — `redirect('account_login')` crashes.** `frontend_views.py:979,1003,1020`; allauth is not installed, so the URL name doesn't exist (NoReverseMatch → 500). Use `'frontend:login'`. Templates `templates/account/*`, `templates/socialaccount/*` are dead (allauth leftovers).
- [x] **C7 — Insecure production defaults.** `config/settings.py`: `DEBUG` defaults to True, hard-coded `SECRET_KEY` fallback. If the server env vars are missing, prod runs with DEBUG on (stack traces + settings exposed). Default DEBUG to False; fail if no secret key when not DEBUG.
- [x] **C8 — Public coupon list.** `CouponViewSet` (`api/views/public.py:263`) lists every active coupon code to anonymous users. Return only coupons flagged public, or remove the list endpoint and keep validate-only.

## 🟠 Multi-shop correctness

M1–M3 fixed 2026-12-12; tests: `ezygrocery.tests.CheckoutIntegrityTests`. Stock uses conditional `F()` updates + `select_for_update`; coupon consumed inside the checkout transaction with usage-limit guard; discount split by shop subtotal; new `Order.checkout_ref` (migration 0023) groups a checkout's orders — coupon use is returned only when all of them are cancelled (`OrderService._release_coupon_if_checkout_cancelled`, reuse it for M6). Also fixed: percentage coupons crashed (float × Decimal).

M6–M7 fixed 2026-12-12; tests: `ezygrocery.tests.OrderStatusFlowTests`. All status changes go through `OrderService.change_status(order, new, by='shop'|'rider'|'customer'|'admin')` (`STATUS_TRANSITIONS` table): final states locked, cancel restocks + returns coupon + fails pending payment, COD delivered → payment completed. Shop API, shop dashboard, rider API, customer cancel and admin bulk actions use it; duplicate customer notification in shop API removed (signal sends it). Rider accept uses `assign_rider_by_id` (row lock). Shops may still ship without a rider (self-delivery).

M5 + M10 fixed 2026-12-12; tests: `ezygrocery.tests.ShopAvailabilityTests`. `Shop.objects.selling()` / `ShopProduct.objects.available()` (active + not suspended; time-based, so use them in `get_queryset`, never in a class-level `queryset`) are used by the public API, all template customer pages, cart add and checkout (`shop.can_sell`). M10: create already checked duplicates; update and races did not — now validated in `validate()` (shop from serializer context) plus IntegrityError → 400.

M9 + M11 fixed 2026-12-12; tests: `ezygrocery.tests.OrderHistoryAndShopChoiceTests`. M11: `OrderItem.shop_product`, `Order.shop`, `Shop.owner`, `Shop.moholla` → PROTECT; `Order.user` → SET_NULL (migration 0024). Admin "remove products from store" deactivates sold products instead of deleting. M9: API (`ShopContextMixin.get_active_shop`) returns 400 `shop_id` when an owner of 2+ shops sends no `X-Shop-Id` — the SPA must send it; template dashboard has a shop switcher (`?shop=<id>`, kept in session).

Round 4 (2026-12-12, DB stays SQLite for now); tests: `ezygrocery.tests.RemainingFixesTests`.
- M4: order numbers `EZ<yymmdd><6 chars>` from `secrets`, checked unique (old `ORD…` numbers keep working).
- M8: `Rider.service_mohollas` (migration 0025; empty = all areas), `Rider.objects.serving(moholla_id)`, `rider.open_orders()` used by notifications and rider API.
- M12: success page lists every order of the checkout (`checkout_ref`) + grand total + discount row; checkout preview uses `DeliveryService.estimate_cart` for all shops (also K3).
- M13: `UniqueConstraint` one cart per user (migration 0026 merges existing duplicates first); `Cart.for_user()`.
- M14: `models.order_link(order, role)` + setting `NOTIFICATION_LINK_TARGET` ('spa' default | 'django').
- M15: decision — minimum order checked once on the whole cart before discount (`DeliveryService.check_minimum_order`); cart page shows a notice.
- M16: OrderAdmin `save_model` routes status edits through `change_status` (superuser = admin rules, others = shop rules); new actions shipped/cancelled.
- M17: decision changed by owner — only **verified** shops are shown and can sell (`shop_selling_q` / `Shop.can_sell` check `is_verified`). Owners still manage unverified shops. Only superusers can verify (ShopAdmin actions; field read-only for others). Tests: `ShopVerificationTests`. `commission_rate` still unused → see D10.
- D2: decision — REST polling: `GET .../messages/?since_id=<id>` on chat and messenger. The React SPA must switch to polling.
- D3: `deploy.sh` (SQLite backup, pip, migrate, collectstatic, check --deploy, restart).
- D4: `www.api.ezygrocery.com` in ALLOWED_HOSTS. D5: `StoreSettings.get_settings()` cached 60s, cleared on save (querysets in other processors are lazy). D6: ShopAdmin counts annotated. D7: API login/register were already throttled; template `/login/` now locks after 10 failures/15 min; token refresh uses normal anon rate.
- Also: `STORAGES` replaces ignored `STATICFILES_STORAGE`; 8 admin `search_fields` used `__username` (crash on search) → `__email`.

- [x] **M1 — Overselling race.** `checkout` (`api/services/order_service.py`) checks stock without lock; `decrement_stock` (`models.py:541`) does read-modify-write. Two customers can buy the last item. Fix: `select_for_update()` on the ShopProducts inside the atomic block, or `F('stock') - qty` with a `stock__gte=qty` conditional update.
- [x] **M2 — Coupon applied outside the transaction.** `_apply_coupon` increments `used_count` before `transaction.atomic()`; if checkout then fails, usage is consumed. `usage_limit` race as well. Cancelled orders never give the usage back.
- [x] **M3 — Coupon discount split equally across shops.** `discount_per_shop = total / len(shops)` then `min(..., shop_subtotal)` → a small shop's cap loses part of the discount. Split proportionally to each shop's subtotal. Also decide who pays the discount (platform vs shop) — Coupon has no `shop` FK.
- [x] **M4 — Order number collisions.** `generate_order_number` = random 8 digits, unique field → rare IntegrityError at checkout, and guessable (see C3). Use date prefix + sequence/ULID and retry.
- [x] **M5 — Inactive / suspended / unverified shops still sell.** Public product queries filter only `ShopProduct.is_active` (`api/views/public.py`), checkout never checks `shop.is_active` or `suspended_until`. `suspended_until` and `commission_rate` exist on Shop but no code uses them.
- [x] **M6 — Shop status changes have no state machine.** `ShopOrderStatusView` (`api/views/shop.py:217`) and `update_order_status` (`shop_views.py:191`) accept any status: delivered → pending, cancel without restoring stock, delivered without rider, payment_status never set to completed for COD.
  Fix: one `OrderService.change_status(order, new, by=...)` with allowed transitions; restock on cancel; mark COD paid on delivered.
- [x] **M7 — Rider accept race.** `RiderAcceptOrderView` (`api/views/rider.py:106`) loads the order without lock and calls `assign_rider` → two riders can accept the same order. Use `OrderService.assign_rider_by_id` (already has `select_for_update`).
- [x] **M8 — Riders notified globally.** New-order notifications go to "first 20 active riders" anywhere (`order_service.py` `_notify_order_created`, `api/views/shop.py:249`), and "available orders" for riders aren't filtered by area. Filter by moholla / distance.
- [x] **M9 — One owner, many shops: silent fallback.** `ShopContextMixin.get_active_shop` (`api/mixins.py`) falls back to `shops.first()` when `X-Shop-Id` is missing; template dashboard (`shop_views.py:28`) always uses the first shop with no switcher. Owners with 2+ shops edit the wrong shop.
- [x] **M10 — Duplicate product → 500.** `ShopProductCreateUpdateSerializer` (`api/serializers/shop.py:10`) doesn't validate `unique_together(shop, master_product)` because `shop` isn't a serializer field → IntegrityError. Validate in the serializer.
- [x] **M11 — Cascades destroy order history.** `OrderItem.shop_product`, `Order.shop`, `Order.user`, `Shop.owner` are `CASCADE` — deleting a product, shop or user deletes past orders and money records. Use `PROTECT` and soft-delete (`is_active=False`).
- [x] **M12 — Multi-shop checkout UX.** Template checkout redirects only to the first order's success page (`frontend_views.py:~950`); delivery preview uses only the first shop (`frontend_views.py:~878`). Customer sees one shop's charge but pays N.
- [x] **M13 — Session cart vs API cart.** Template site uses a session/user cart (`frontend_views.get_or_create_cart`), API uses a user-only cart. `Cart` has no uniqueness on `user` → `get_or_create(user=...)` can raise MultipleObjectsReturned after `merge_carts`.
- [x] **M14 — Wrong notification links.** Links point to SPA routes (`/shop-portal/...`, `/rider-portal/...`, `/dashboard/orders`) that don't exist in the Django template site.
- [x] **M15 — Minimum order applied per shop.** `DeliveryService.calculate` (`api/services/delivery_service.py:83`) checks `minimum_order_amount` against each shop's subtotal after discount, so a ৳400 cart split ৳300 + ৳100 fails. Decide: minimum per cart or per shop, and show it in the cart before checkout.
- [x] **M16 — Admin change form bypasses the state machine.** Editing `status` directly on the Order admin page (`admin.py` OrderAdmin) skips `change_status` (no restock/coupon/payment). Make `status` read-only there and use actions, or call `change_status` in `save_model`.
- [x] **M17 — `is_verified` and `commission_rate` unused.** Unverified shops sell normally (deliberately left as is: hiding them could empty the live catalog). Decide whether verification is required; commission is never calculated/settled per order.
- [x] **M18 — Product search ignored the customer's area.** `/public/shop-products/` and `/public/products/<slug>/shops/` listed every area's shops. Added `moholla_slug` + `category` filters (`api/views/public.py` ShopProductViewSet); Next.js search/category/home pass the chosen area.

## 🟡 Medium

- [ ] **D1 — SQLite in production** with several Passenger workers (log shows "unable to open database file", "Reached max children"). Move to MySQL/PostgreSQL (cPanel offers both).
- [x] **D2 — WebSocket chat can't work on Passenger (WSGI).** Channels/daphne are installed but production is WSGI, and `channels_redis` isn't in requirements. Either run daphne/uvicorn elsewhere or use polling.
- [x] **D3 — Deploy drift.** `stderr.log` has 220× `MasterProduct has no attribute SALE_MODE_PACK` — server ran new `qty_utils.py` with old `models.py`. Use git + a single deploy step (pull, migrate, collectstatic, `touch tmp/restart.txt`).
- [x] **D4 — `ALLOWED_HOSTS` misses `www.api.ezygrocery.com`** (DisallowedHost spam in log). Add it or redirect it in .htaccess.
- [x] **D5 — ~11 DB queries per page from context processors** (`context_processors.py`), with no caching. Cache store settings/categories/promotions (e.g. 5 min) and skip them for `/api/` requests.
- [x] **D6 — N+1 in `Cart.total_price`** (fine) but `Shop.total_sales()/total_orders()` used in admin lists run per row. Annotate in the admin queryset.
- [x] **D7 — Throttling too loose for auth.** `'auth': '20/hour'` rate exists but check it's actually applied to login/register/OTP views.
- [ ] **D8 — Two migrations numbered 0002** + merge 0009. Works, but squash before moving to a new DB.
- [ ] **D9 — No real payment flow** for bKash/Nagad: choices exist, Payment rows stay `pending`, no gateway or transaction-id verification.
- [ ] **D10 — Commission never calculated.** `Shop.commission_rate` exists but no per-order commission / shop payout ledger. Needs a business decision (on items subtotal? after discount? who pays coupon?).

## ⚪ Cleanup (do with the template redesign)

- [ ] **K1** (partly done: old/backup frontend templates and allauth `account/`, `socialaccount/` removed in the redesign) Still to delete: `ui/`, `demoimport_complete.py`, `php.ini`, `cgi-bin/`, `__pycache__` at root.
- [x] **K2** `README.md` says Django 5.2 + Redis; requirements say Django 6. Update.
- [x] **K3** Duplicated haversine in `frontend_views.checkout_view` — use `DeliveryService`.
- [x] **K4** No git repository: start one so every change is reviewable and deploys are reproducible. ✅ git initialised (branch `main`).

## Suggested order
D1 database (deferred by owner) → D9 payment gateway → D10 commission → K1 cleanup → template redesign done (`static/ezy/ezy.css` + `templates/frontend/`), Next.js next.
