# EzyGrocery — multi-shop grocery marketplace (Django 6 + DRF)

Bangladesh local-shop delivery: customers order from many shops in a moholla (area); shop owners, riders and admins each have their own API. Live: React SPA at ezygrocery.com → API at api.ezygrocery.com (cPanel Passenger, WSGI, SQLite). Planned: Next.js frontend; until then the Django templates must look exactly like ezygrocery.com.

Reply to the user in Bengali (Banglish is fine). Code, comments, commit messages in English.

## Working rules (token budget matters)
1. **Do not scan the repo.** Use the map below, then `grep -n` for the symbol and read only that range (`sed -n A,Bp`). Never read a whole file over 300 lines.
2. **Known problems live in `docs/ISSUES.md`** (ID, file:line, fix). Read that, not the code, to decide what to work on; tick items off there when fixed.
3. Think before coding: state assumptions; if a request has two readings, ask instead of guessing.
4. Simplicity first: the minimum code that solves the asked problem. No speculative abstractions, no new deps without asking.
5. Surgical changes: touch only lines the task needs; match existing style; don't reformat or "improve" neighbours. Remove only the dead code your own change created.
6. Goal-driven: turn the task into a check (a test in `ezygrocery/tests.py` or a `manage.py` command), make it pass, report the result.
7. Answers: show the diff/result, skip long explanations unless asked.

## Commands
```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py test ezygrocery            # 71 tests, ~90s
.venv/bin/python manage.py test ezygrocery.tests.RiderAssignmentTests
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py runserver
```
Local runs need `DJANGO_DEBUG=1` (set for Claude in `.claude/settings.json`); production needs `DJANGO_SECRET_KEY`.
Setup if `.venv` is missing: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Code map (one Django app: `ezygrocery/`)
| Area | File | Notes |
|---|---|---|
| Settings | `config/settings.py` | UNFOLD admin menu is lines ~200–560, skip it |
| URLs | `config/urls.py` → `frontend_urls.py`, `shop_urls.py`, `api/urls.py` | API at `/api/v1/` |
| Models | `models.py` (2085 lines) | User 33, Moholla 108, Shop 136, Category 235, MasterProduct 297, ShopProduct 409, Cart 581, Customer 630, Rider 694, Order 712, OrderItem 1049, Payment 1065, Coupon 1241, StoreSettings 1502, Order signals ~1740–1810, Chat 1820+, Notification 1928 |
| Order logic | `api/services/order_service.py` | checkout() splits cart into one Order per shop |
| Cart logic | `api/services/cart_service.py` | API cart (user only) |
| Delivery fee | `api/services/delivery_service.py` | distance + weight slabs |
| Qty rules | `qty_utils.py` | pack vs weight (kg) sale_mode |
| API views | `api/views/{public,customer,shop,rider,admin,auth,chat,messenger}.py` | shop scoping via `api/mixins.py` ShopContextMixin (`X-Shop-Id` header) |
| Permissions | `api/permissions.py` | IsCustomer / IsShopOwner / IsRider / IsSuperAdmin |
| Template site | `frontend_views.py` + `templates/frontend/` (+ `includes/`) | styles in `static/ezy/ezy.css` (no Tailwind); base.html = layout + `EZY` JS helpers |
| Shop dashboard (templates) | `shop_views.py` + `templates/shop_dashboard/` | extends `templates/panel/base.html` (app shell: sidebar desktop, bottom tabs mobile) |
| Rider web app | `rider_views.py`, `rider_urls.py` (`/rider/`) + `templates/rider/` | same panel shell; status via OrderService |
| Next.js storefront | `web/` (`app/` routes, `components/Store.js` state, `app/globals.css`) | customer flow moholla → shop → bag; `corepack pnpm dev` (no npm on this machine); see `web/README.md` |
| Admin | `admin.py` (1712 lines), `admin_views.py` | django-unfold |
| WebSocket | `consumers.py`, `routing.py`, `ws_auth.py` | needs ASGI; not running on Passenger |

## Domain model in one breath
Moholla → many Shops (owner = User). MasterProduct (global catalog) → ShopProduct (per-shop price/stock). Cart holds ShopProducts from many shops; checkout creates one Order per shop. Order → OrderItems, Payment, optional Rider. Coupon is global (not per shop).

## Multi-shop invariants (never break)
- Every shop-owner query is filtered by the active shop (`get_active_shop()`), never by id alone.
- Customer-facing queries use `Shop.objects.selling()` / `ShopProduct.objects.available()` (active + verified + not suspended; inside `get_queryset`, not class-level).
- Order status changes only via `OrderService.change_status(..., by=...)`.
- Never expose `cost_price` / profit fields in public or customer serializers.
- Stock changes go through `ShopProduct.decrement_stock/increment_stock` inside `transaction.atomic()`.
- Money is `Decimal`, never float.

## Don't read (large / generated / secret)
`db.sqlite3`, `stderr.log`, `logs/`, `staticfiles/`, `media/`, `.venv/`, `ui/`, `templates/frontend/*_old*.html`, `*_backup*.html`, `demoimport_complete.py`, old migrations (read only the latest one if needed). These are also blocked in `.claude/settings.json`.
