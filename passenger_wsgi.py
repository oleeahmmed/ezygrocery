import os
import sys

# Project directory
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

# Add project directory to Python path
sys.path.insert(0, PROJECT_DIR)

# Set Django settings module
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Load Django WSGI application
from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()