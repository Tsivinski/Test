"""
Feature store implementation for Standard version
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from pathlib import Path
import joblib
import json
from datetime import datetime

from src.config.standard_config import *

class FeatureStore:
    """Simple feature store implementation"""
    
    def __init__(self, base_dir: str = "data/features"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.feature_registry = {}
    
    def register_feature(self, name: str, description: str, feature_type: str = "numerical"):
        """Register a new feature"""
        self.feature_registry[name] = {
            'description': description,
            'type': feature_type,
            'created_at': datetime.now().isoformat()
        }
        
        # Save registry
        self.save_registry()
    
    def save_registry(self):
        """Save feature registry to file"""
        registry_file = self.base_dir / "feature_registry.json"
        with open(registry_file, 'w') as f:
            json.dump(self.feature_registry, f, indent=2)
    
    def load_registry(self):
        """Load feature registry from file"""
        registry_file = self.base_dir / "feature_registry.json"
        if registry_file.exists():
            with open(registry_file, 'r') as f:
                self.feature_registry = json.load(f)
    
    def compute_features(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """Compute features from raw data"""
        features = []
        
        for sample in data:
            feature_dict = {
                'template_score': sample.get('template_score', 0.0),
                'has_producer': float(sample.get('has_producer', False)),
                'mod_after_create': float(sample.get('mod_after_create', False)),
                'has_issuer': float(sample.get('has_issuer', False)),
                'has_amount': float(sample.get('has_amount', False)),
                'has_datetime': float(sample.get('has_datetime', False))
            }
            features.append(feature_dict)
        
        return pd.DataFrame(features)
    
    def save_features(self, features: pd.DataFrame, name: str, version: str = "latest"):
        """Save computed features"""
        feature_dir = self.base_dir / name
        feature_dir.mkdir(parents=True, exist_ok=True)
        
        # Save features
        feature_file = feature_dir / f"{version}.parquet"
        features.to_parquet(feature_file)
        
        # Save metadata
        metadata = {
            'name': name,
            'version': version,
            'created_at': datetime.now().isoformat(),
            'shape': features.shape,
            'columns': list(features.columns),
            'dtypes': features.dtypes.to_dict()
        }
        
        metadata_file = feature_dir / f"{version}_metadata.json"
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        print(f"💾 Features saved: {feature_file}")
        return str(feature_file)
    
    def load_features(self, name: str, version: str = "latest") -> pd.DataFrame:
        """Load computed features"""
        feature_file = self.base_dir / name / f"{version}.parquet"
        
        if not feature_file.exists():
            raise FileNotFoundError(f"Features not found: {feature_file}")
        
        features = pd.read_parquet(feature_file)
        print(f"📖 Features loaded: {feature_file}")
        return features
    
    def get_feature_info(self, name: str, version: str = "latest") -> Dict[str, Any]:
        """Get feature metadata"""
        metadata_file = self.base_dir / name / f"{version}_metadata.json"
        
        if not metadata_file.exists():
            raise FileNotFoundError(f"Metadata not found: {metadata_file}")
        
        with open(metadata_file, 'r') as f:
            return json.load(f)
    
    def list_features(self) -> List[Dict[str, Any]]:
        """List all available features"""
        features = []
        
        for feature_dir in self.base_dir.iterdir():
            if feature_dir.is_dir():
                metadata_files = list(feature_dir.glob("*_metadata.json"))
                for metadata_file in metadata_files:
                    with open(metadata_file, 'r') as f:
                        metadata = json.load(f)
                        features.append(metadata)
        
        return features
    
    def create_feature_pipeline(self, name: str) -> 'FeaturePipeline':
        """Create a feature pipeline"""
        return FeaturePipeline(self, name)

class FeaturePipeline:
    """Feature pipeline for processing data"""
    
    def __init__(self, feature_store: FeatureStore, name: str):
        self.feature_store = feature_store
        self.name = name
        self.steps = []
    
    def add_step(self, step_name: str, function, **kwargs):
        """Add a processing step to the pipeline"""
        self.steps.append({
            'name': step_name,
            'function': function,
            'kwargs': kwargs
        })
    
    def fit(self, data: List[Dict[str, Any]]):
        """Fit the pipeline on data"""
        processed_data = data.copy()
        
        for step in self.steps:
            step['function'](processed_data, **step['kwargs'])
        
        return processed_data
    
    def transform(self, data: List[Dict[str, Any]]):
        """Transform data through the pipeline"""
        return self.fit(data)
    
    def fit_transform(self, data: List[Dict[str, Any]]):
        """Fit and transform data"""
        return self.fit(data)

def main():
    """Main function to demonstrate feature store"""
    print("🔍 Starting Feature Store Demo")
    
    # Initialize feature store
    feature_store = FeatureStore()
    
    # Register features
    feature_store.register_feature('template_score', 'Template matching score', 'numerical')
    feature_store.register_feature('has_producer', 'PDF producer presence', 'binary')
    feature_store.register_feature('mod_after_create', 'Modification after creation flag', 'binary')
    feature_store.register_feature('has_issuer', 'Issuer bank presence', 'binary')
    feature_store.register_feature('has_amount', 'Amount field presence', 'binary')
    feature_store.register_feature('has_datetime', 'DateTime field presence', 'binary')
    
    # Sample data
    sample_data = [
        {
            'template_score': 0.8,
            'has_producer': True,
            'mod_after_create': False,
            'has_issuer': True,
            'has_amount': True,
            'has_datetime': True
        },
        {
            'template_score': 0.3,
            'has_producer': False,
            'mod_after_create': True,
            'has_issuer': False,
            'has_amount': False,
            'has_datetime': False
        }
    ]
    
    # Compute features
    features = feature_store.compute_features(sample_data)
    print(f"📊 Computed features shape: {features.shape}")
    
    # Save features
    feature_store.save_features(features, 'pdf_check_features', 'v1.0')
    
    # Load features
    loaded_features = feature_store.load_features('pdf_check_features', 'v1.0')
    print(f"📖 Loaded features shape: {loaded_features.shape}")
    
    # List features
    feature_list = feature_store.list_features()
    print(f"📋 Available features: {len(feature_list)}")
    
    print("✅ Feature store demo completed!")

if __name__ == "__main__":
    main()
