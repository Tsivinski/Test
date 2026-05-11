"""
Input validation middleware for security
"""

import os
import re
from functools import wraps
from flask import request, jsonify
from werkzeug.utils import secure_filename

# Allowed file extensions
ALLOWED_EXTENSIONS = {'.pdf'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

def validate_file_upload():
    """
    Validate uploaded file for security
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'file' not in request.files:
                return jsonify({"error": "No file provided"}), 400
            
            file = request.files['file']
            if file.filename == '':
                return jsonify({"error": "No file selected"}), 400
            
            # Check file extension
            if not file.filename.lower().endswith('.pdf'):
                return jsonify({"error": "Only PDF files are allowed"}), 400
            
            # Check file size
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            file.seek(0)
            
            if file_size > MAX_FILE_SIZE:
                return jsonify({
                    "error": f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)}MB"
                }), 400
            
            # Secure filename
            file.filename = secure_filename(file.filename)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def validate_pagination():
    """
    Validate pagination parameters
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                page = int(request.args.get('page', 1))
                limit = int(request.args.get('limit', 50))
                
                if page < 1:
                    return jsonify({"error": "Page must be >= 1"}), 400
                if limit < 1 or limit > 100:
                    return jsonify({"error": "Limit must be between 1 and 100"}), 400
                
                # Add validated params to request context
                request.validated_page = page
                request.validated_limit = limit
                
            except ValueError:
                return jsonify({"error": "Invalid pagination parameters"}), 400
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def validate_label_data():
    """
    Validate label data for check labeling
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json"}), 400
            
            data = request.get_json()
            if not data:
                return jsonify({"error": "No JSON data provided"}), 400
            
            # Validate required fields
            if 'check_id' not in data:
                return jsonify({"error": "check_id is required"}), 400
            
            if 'label' not in data:
                return jsonify({"error": "label is required"}), 400
            
            # Validate check_id
            try:
                check_id = int(data['check_id'])
                if check_id < 1:
                    return jsonify({"error": "check_id must be positive"}), 400
            except (ValueError, TypeError):
                return jsonify({"error": "check_id must be a positive integer"}), 400
            
            # Validate label
            valid_labels = [0, 1, 'Original', 'Fake', 'Suspicious']
            if data['label'] not in valid_labels:
                return jsonify({
                    "error": f"label must be one of: {valid_labels}"
                }), 400
            
            # Add validated data to request context
            request.validated_data = data
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def sanitize_input(text, max_length=1000):
    """
    Sanitize user input to prevent XSS and injection attacks
    
    Args:
        text: Input text to sanitize
        max_length: Maximum allowed length
    
    Returns:
        Sanitized text
    """
    if not text:
        return ""
    
    # Limit length
    text = text[:max_length]
    
    # Remove potentially dangerous characters
    text = re.sub(r'[<>"\']', '', text)
    
    # Remove script tags
    text = re.sub(r'<script.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
    
    # Remove javascript: URLs
    text = re.sub(r'javascript:', '', text, flags=re.IGNORECASE)
    
    return text.strip()

def validate_company_name(name):
    """
    Validate company name for security
    
    Args:
        name: Company name to validate
    
    Returns:
        tuple: (is_valid, sanitized_name, error_message)
    """
    if not name or not isinstance(name, str):
        return False, "", "Company name is required"
    
    # Sanitize input
    sanitized = sanitize_input(name, max_length=100)
    
    if len(sanitized) < 2:
        return False, "", "Company name must be at least 2 characters"
    
    if len(sanitized) > 100:
        return False, "", "Company name too long"
    
    # Check for valid characters only
    if not re.match(r'^[a-zA-Zа-яА-Я0-9\s\-_\.]+$', sanitized):
        return False, "", "Company name contains invalid characters"
    
    return True, sanitized, ""

def validate_user_input(first_name, last_name):
    """
    Validate user name inputs
    
    Args:
        first_name: First name
        last_name: Last name
    
    Returns:
        tuple: (is_valid, sanitized_first, sanitized_last, error_message)
    """
    # Sanitize inputs
    sanitized_first = sanitize_input(first_name, max_length=50)
    sanitized_last = sanitize_input(last_name, max_length=50)
    
    if not sanitized_first or len(sanitized_first) < 1:
        return False, "", "", "First name is required"
    
    if not sanitized_last or len(sanitized_last) < 1:
        return False, "", "", "Last name is required"
    
    # Check for valid characters
    if not re.match(r'^[a-zA-Zа-яА-Я\s\-\.]+$', sanitized_first):
        return False, "", "", "First name contains invalid characters"
    
    if not re.match(r'^[a-zA-Zа-яА-Я\s\-\.]+$', sanitized_last):
        return False, "", "", "Last name contains invalid characters"
    
    return True, sanitized_first, sanitized_last, ""
