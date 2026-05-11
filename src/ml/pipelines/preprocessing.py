"""
Preprocessing pipeline for PDF check analysis
"""

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import StandardScaler, LabelEncoder
from typing import Dict, Any, List

class PDFFeatureExtractor(BaseEstimator, TransformerMixin):
    """Extract features from PDF metadata and content"""
    
    def __init__(self):
        self.feature_keys = [
            'template_score', 'has_producer', 'mod_after_create',
            'has_issuer', 'has_amount', 'has_datetime'
        ]
    
    def fit(self, X, y=None):
        return self
    
    def transform(self, X):
        """Transform raw data to features"""
        if isinstance(X, dict):
            # Single sample
            features = np.array([
                X.get(key, 0.0) for key in self.feature_keys
            ]).reshape(1, -1)
        elif isinstance(X, list):
            # Multiple samples
            features = np.array([
                [sample.get(key, 0.0) for key in self.feature_keys]
                for sample in X
            ])
        else:
            raise ValueError("X must be dict or list of dicts")
        
        return features

class BankEncoder(BaseEstimator, TransformerMixin):
    """Encode bank names to numerical labels"""
    
    def __init__(self):
        self.encoder = LabelEncoder()
        self.bank_labels = [
            'Сбербанк', 'ВТБ', 'Т-Банк', 'Альфабанк', 'ПСБ', 'Райффайзен',
            'Открытие', 'Россельхозбанк', 'Газпромбанк', 'МКБ', 'Уралсиб',
            'Росбанк', 'Юникредит', 'Акбарс', 'Татфондбанк', 'Ozon', 'Другой'
        ]
    
    def fit(self, X, y=None):
        self.encoder.fit(self.bank_labels)
        return self
    
    def transform(self, X):
        """Transform bank names to encoded labels"""
        if isinstance(X, str):
            X = [X]
        
        # Handle unknown banks
        X_processed = []
        for bank in X:
            if bank not in self.bank_labels:
                bank = 'Другой'
            X_processed.append(bank)
        
        return self.encoder.transform(X_processed)
    
    def inverse_transform(self, X):
        """Transform encoded labels back to bank names"""
        return self.encoder.inverse_transform(X)

class PreprocessingPipeline:
    """Complete preprocessing pipeline"""
    
    def __init__(self):
        self.feature_extractor = PDFFeatureExtractor()
        self.scaler = StandardScaler()
        self.bank_encoder = BankEncoder()
        self.is_fitted = False
    
    def fit(self, X, y=None):
        """Fit the preprocessing pipeline"""
        # Extract features
        X_features = self.feature_extractor.fit_transform(X)
        
        # Fit scaler
        self.scaler.fit(X_features)
        
        # Fit bank encoder if y is provided
        if y is not None and 'bank' in y:
            self.bank_encoder.fit(y['bank'])
        
        self.is_fitted = True
        return self
    
    def transform(self, X):
        """Transform data through the pipeline"""
        if not self.is_fitted:
            raise ValueError("Pipeline must be fitted before transform")
        
        # Extract features
        X_features = self.feature_extractor.transform(X)
        
        # Scale features
        X_scaled = self.scaler.transform(X_features)
        
        return X_scaled
    
    def save(self, filepath):
        """Save the pipeline"""
        pipeline_data = {
            'feature_extractor': self.feature_extractor,
            'scaler': self.scaler,
            'bank_encoder': self.bank_encoder,
            'is_fitted': self.is_fitted
        }
        joblib.dump(pipeline_data, filepath)
    
    def load(self, filepath):
        """Load the pipeline"""
        pipeline_data = joblib.load(filepath)
        self.feature_extractor = pipeline_data['feature_extractor']
        self.scaler = pipeline_data['scaler']
        self.bank_encoder = pipeline_data['bank_encoder']
        self.is_fitted = pipeline_data['is_fitted']
        return self
