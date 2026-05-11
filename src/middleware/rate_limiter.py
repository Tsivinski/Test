"""
Rate limiting middleware for Flask application
"""

import time
from collections import defaultdict, deque
from functools import wraps
from flask import request, jsonify, g

# In-memory rate limiting storage
_rate_limits = defaultdict(lambda: deque())
_user_limits = defaultdict(lambda: {'requests': deque(), 'last_reset': time.time()})

def rate_limit(requests_per_minute=60, requests_per_hour=1000):
    """
    Rate limiting decorator
    
    Args:
        requests_per_minute: Maximum requests per minute
        requests_per_hour: Maximum requests per hour
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get client identifier
            client_id = get_client_identifier()
            now = time.time()
            
            # Clean old requests
            _rate_limits[client_id] = deque(
                req_time for req_time in _rate_limits[client_id] 
                if now - req_time < 3600  # Keep only last hour
            )
            
            # Check hourly limit
            if len(_rate_limits[client_id]) >= requests_per_hour:
                return jsonify({
                    "error": "Rate limit exceeded", 
                    "message": f"Maximum {requests_per_hour} requests per hour"
                }), 429
            
            # Check minute limit
            recent_requests = [req_time for req_time in _rate_limits[client_id] 
                             if now - req_time < 60]
            if len(recent_requests) >= requests_per_minute:
                return jsonify({
                    "error": "Rate limit exceeded", 
                    "message": f"Maximum {requests_per_minute} requests per minute"
                }), 429
            
            # Add current request
            _rate_limits[client_id].append(now)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_client_identifier():
    """Get unique client identifier for rate limiting"""
    # Try to get user ID from auth header
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Basic '):
        import base64
        try:
            userpass = base64.b64decode(auth_header[6:]).decode('utf-8')
            user, _ = userpass.split(':', 1)
            return f"user:{user}"
        except:
            pass
    
    # Fallback to IP address
    return f"ip:{request.remote_addr}"

def user_rate_limit(requests_per_minute=10):
    """
    User-specific rate limiting for bot operations
    
    Args:
        requests_per_minute: Maximum requests per minute per user
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Extract user ID from context (for bot handlers)
            user_id = getattr(g, 'user_id', None)
            if not user_id:
                # Fallback to IP
                user_id = f"ip:{request.remote_addr}"
            
            now = time.time()
            user_data = _user_limits[user_id]
            
            # Reset counter if needed
            if now - user_data['last_reset'] > 60:
                user_data['requests'].clear()
                user_data['last_reset'] = now
            
            # Check limit
            if len(user_data['requests']) >= requests_per_minute:
                return jsonify({
                    "error": "Rate limit exceeded", 
                    "message": f"Maximum {requests_per_minute} requests per minute per user"
                }), 429
            
            # Add current request
            user_data['requests'].append(now)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator
