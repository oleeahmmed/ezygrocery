# EzyGrocery - কাছের দোকান

A comprehensive Django-based local grocery delivery platform connecting customers with nearby shops in Bangladesh.

## Features

### 🏪 Multi-Shop Management
- Shop registration and verification system
- Location-based shop discovery (Moholla/area-wise)
- Shop performance tracking and analytics
- Commission-based revenue model

### 📦 Product Management
- Master product catalog system
- Shop-specific product inventory
- Product reviews and ratings
- Category-based organization
- SKU and barcode support

### 🛒 Order & Cart System
- Session-based and user-based cart
- Multi-status order tracking (pending, processing, shipped, delivered, cancelled)
- Order management for shops
- Refund request handling

### 🚴 Delivery Management
- Rider registration with verification (NID, driving license)
- Dynamic delivery fee calculation
- Distance-based pricing slabs
- Surge pricing policies
- Rider earnings and cash deposit tracking

### 👥 User Management
- Customer profiles with location
- Shop owner accounts
- Rider accounts
- Role-based access control

### 🎯 Marketing & Promotions
- Coupon system (percentage/fixed discount)
- Hero sliders for homepage
- Special offers and promotions
- SEO optimization for all major models

### 📊 Analytics & Reports
- Shop sales reports
- Order tracking and analytics
- Search query tracking
- Rider performance metrics

### 🌐 Content Management
- Blog posts with SEO
- FAQ management
- Contact form submissions
- Sitemap configuration

## Tech Stack

- **Framework**: Django 6 + Django REST Framework (JWT via simplejwt), API at `/api/v1/`
- **Database**: SQLite (current production too; MySQL/PostgreSQL move planned)
- **Admin Panel**: Django Unfold
- **Frontend**: live site is a React SPA (ezygrocery.com) on this API; Django templates kept in sync; Next.js planned
- **Realtime chat**: Channels/WebSocket needs ASGI; on cPanel Passenger use REST polling (`?since_id=`)
- **Language**: Bengali UI

## Installation (local)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
DJANGO_DEBUG=1 .venv/bin/python manage.py migrate
DJANGO_DEBUG=1 .venv/bin/python manage.py createsuperuser
DJANGO_DEBUG=1 .venv/bin/python manage.py runserver
DJANGO_DEBUG=1 .venv/bin/python manage.py test ezygrocery
```

`DJANGO_DEBUG` defaults to off. In production set `DJANGO_SECRET_KEY` (required),
optionally `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `NOTIFICATION_LINK_TARGET` (`spa` | `django`).

## Deploy (cPanel / Passenger)

Upload the code, activate the app's virtualenv, then run `./deploy.sh`
(backs up SQLite, installs requirements, migrates, collects static, restarts Passenger).

## Multi-shop API notes

- Shop owners with more than one shop must send `X-Shop-Id` on shop API calls.
- Order status changes only through `OrderService.change_status` (see `docs/ISSUES.md`).
- Known issues and their status: `docs/ISSUES.md`.

## Project Structure

```
ezygrocery/
├── config/                 # Project configuration
│   ├── settings.py        # Django settings
│   ├── urls.py            # URL routing
│   └── wsgi.py            # WSGI config
├── ezygrocery/            # Main application
│   ├── models.py          # Database models
│   ├── admin.py           # Admin configuration
│   ├── views.py           # View logic
│   ├── context_processors.py  # Template context
│   ├── migrations/        # Database migrations
│   ├── static/            # Static files
│   └── templates/         # HTML templates
├── static/                # Global static files
├── staticfiles/           # Collected static files
├── media/                 # User uploads
├── templates/             # Global templates
├── logs/                  # Application logs
├── manage.py              # Django management script
└── requirements.txt       # Python dependencies
```

## Key Models

- **Moholla**: Geographic areas/neighborhoods
- **Shop**: Store information and management
- **MasterProduct**: Central product catalog
- **ShopProduct**: Shop-specific product inventory
- **Order**: Customer orders
- **Customer**: Customer profiles
- **Rider**: Delivery personnel
- **Coupon**: Discount codes
- **Category**: Product categories

## Configuration

### Environment Variables
Set these in cPanel > Setup Python App (no `.env` loader is used):
`DJANGO_SECRET_KEY` (required in production), `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`,
`CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `NOTIFICATION_LINK_TARGET`, `REDIS_URL` (only for WebSocket under ASGI).

### Admin Panel
The project uses Django Unfold for a modern admin interface with:
- Custom sidebar navigation
- Bengali language support
- Organized sections for different modules
- Custom styling and branding

## Deployment

See "Deploy (cPanel / Passenger)" above. Still open: database move off SQLite,
email backend (currently console), payment gateway for bKash/Nagad.

### Security Settings
The project includes production-ready security settings:
- HTTPS redirect
- Secure cookies
- XSS protection
- Content type sniffing protection
- HSTS headers

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## License

[Add your license here]

## Support

For support, email [your-email] or create an issue in the repository.

## Acknowledgments

- Django Unfold for the admin interface
- Django community for excellent documentation
