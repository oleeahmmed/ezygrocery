"""
Utility functions for ezygrocery app
"""
from math import radians, sin, cos, sqrt, atan2
from decimal import Decimal


def calculate_haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate distance between two points on Earth using Haversine formula
    
    Args:
        lat1, lon1: Latitude and longitude of first point
        lat2, lon2: Latitude and longitude of second point
    
    Returns:
        Distance in kilometers (rounded to 2 decimal places)
    """
    if not all([lat1, lon1, lat2, lon2]):
        return None
    
    # Radius of Earth in kilometers
    R = 6371.0
    
    # Convert to radians
    lat1_rad = radians(float(lat1))
    lon1_rad = radians(float(lon1))
    lat2_rad = radians(float(lat2))
    lon2_rad = radians(float(lon2))
    
    # Haversine formula
    dlon = lon2_rad - lon1_rad
    dlat = lat2_rad - lat1_rad
    a = sin(dlat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    distance = R * c
    
    return round(distance, 2)


def calculate_delivery_charge_by_distance(distance, base_charge=60):
    """
    Calculate delivery charge based on distance
    
    Args:
        distance: Distance in kilometers
        base_charge: Base delivery charge
    
    Returns:
        Total delivery charge
    """
    from .models import DistanceSlab
    
    if not distance:
        return Decimal(str(base_charge))
    
    # Check distance slabs for additional charges
    slab = DistanceSlab.objects.filter(
        min_distance__lte=distance,
        max_distance__gte=distance
    ).first()
    
    if slab:
        return Decimal(str(base_charge)) + slab.additional_charge
    
    return Decimal(str(base_charge))


def calculate_rider_payout(delivery_fee, distance=None, surge_multiplier=1.0):
    """
    Calculate rider payout from delivery fee
    
    Args:
        delivery_fee: Total delivery fee collected
        distance: Delivery distance in km (optional)
        surge_multiplier: Surge pricing multiplier (default 1.0)
    
    Returns:
        Dictionary with payout breakdown
    """
    delivery_fee = Decimal(str(delivery_fee))
    
    # Base payout (70% of delivery fee)
    base_payout = delivery_fee * Decimal('0.70')
    
    # Distance bonus (if distance > 5km, add 10 taka per extra km)
    distance_bonus = Decimal('0.00')
    if distance and distance > 5:
        extra_km = distance - 5
        distance_bonus = Decimal(str(extra_km)) * Decimal('10.00')
    
    # Surge bonus
    surge_bonus = Decimal('0.00')
    if surge_multiplier > 1.0:
        surge_bonus = base_payout * (Decimal(str(surge_multiplier)) - Decimal('1.0'))
    
    total = base_payout + distance_bonus + surge_bonus
    
    return {
        'base_payout': base_payout,
        'distance_bonus': distance_bonus,
        'surge_bonus': surge_bonus,
        'total': total
    }


def get_available_riders(latitude=None, longitude=None, max_distance=10):
    """
    Get available riders, optionally filtered by proximity
    
    Args:
        latitude: Customer latitude (optional)
        longitude: Customer longitude (optional)
        max_distance: Maximum distance in km (default 10)
    
    Returns:
        QuerySet of available riders
    """
    from .models import Rider
    
    riders = Rider.objects.filter(is_active=True)
    
    # TODO: Add proximity filtering when rider location tracking is implemented
    # For now, return all active riders
    
    return riders.order_by('-rating', '-on_time_rate')


def estimate_delivery_time(distance, base_time_minutes=30):
    """
    Estimate delivery time based on distance
    
    Args:
        distance: Distance in kilometers
        base_time_minutes: Base delivery time in minutes
    
    Returns:
        Estimated delivery time in minutes
    """
    if not distance:
        return base_time_minutes
    
    # Assume average speed of 20 km/h in city traffic
    travel_time = (distance / 20) * 60  # Convert to minutes
    
    # Add base preparation time
    total_time = base_time_minutes + travel_time
    
    return int(total_time)
