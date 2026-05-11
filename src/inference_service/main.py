"""
FastAPI inference service for PDF Check Standard
"""

import os
import json
import torch
import numpy as np
from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from typing import Dict, Any, List
import time

from src.config.seed import set_global_seed
from src.config.standard_config import *
from src.ml.multitask_model import MultiTaskNet, predict_multitask

# Set seed for reproducibility
set_global_seed()

# Initialize FastAPI app
app = FastAPI(
    title="PDF Check Standard API",
    description="ML inference service for PDF check authentication",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus metrics
REQUEST_COUNT = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint'])
REQUEST_DURATION = Histogram('http_request_duration_seconds', 'HTTP request duration')
PREDICTION_COUNT = Counter('predictions_total', 'Total predictions made')
PREDICTION_DURATION = Histogram('prediction_duration_seconds', 'Prediction duration')

# Global model variable
model = None

class PredictionRequest(BaseModel):
    """Request model for predictions"""
    features: Dict[str, float]

class PredictionResponse(BaseModel):
    """Response model for predictions"""
    prediction: Dict[str, Any]
    confidence: float
    processing_time: float

def load_model():
    """Load the trained model"""
    global model
    
    model_path = MODELS_DIR / "standard_model.pt"
    if not model_path.exists():
        raise FileNotFoundError(f"Model not found at {model_path}")
    
    checkpoint = torch.load(model_path, map_location='cpu')
    
    model = MultiTaskNet(
        input_size=checkpoint['input_size'],
        num_banks=checkpoint['num_banks']
    )
    model.load_state_dict(checkpoint['model_state_dict'])
    model.eval()
    
    print(f"✅ Model loaded from {model_path}")

@app.on_event("startup")
async def startup_event():
    """Initialize the service"""
    print("🚀 Starting PDF Check Standard API...")
    load_model()
    print("✅ Service ready")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "model_loaded": model is not None,
        "timestamp": time.time()
    }

@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    from fastapi import Response
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.post("/predict", response_model=PredictionResponse)
async def predict(request: PredictionRequest):
    """Make a prediction"""
    start_time = time.time()
    
    try:
        # Record metrics
        REQUEST_COUNT.labels(method='POST', endpoint='/predict').inc()
        
        # Make prediction
        prediction_start = time.time()
        result = predict_multitask(request.features)
        prediction_time = time.time() - prediction_start
        
        # Record prediction metrics
        PREDICTION_COUNT.inc()
        PREDICTION_DURATION.observe(prediction_time)
        
        processing_time = time.time() - start_time
        REQUEST_DURATION.observe(processing_time)
        
        if result is None:
            raise HTTPException(status_code=500, detail="Prediction failed")
        
        return PredictionResponse(
            prediction=result,
            confidence=result.get('authenticity_confidence', 0.0),
            processing_time=processing_time
        )
        
    except Exception as e:
        print(f"❌ Prediction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/predict_batch")
async def predict_batch(requests: List[PredictionRequest]):
    """Make batch predictions"""
    start_time = time.time()
    
    try:
        # Record metrics
        REQUEST_COUNT.labels(method='POST', endpoint='/predict_batch').inc()
        
        results = []
        for request in requests:
            result = predict_multitask(request.features)
            if result is not None:
                results.append(result)
        
        processing_time = time.time() - start_time
        REQUEST_DURATION.observe(processing_time)
        
        return {
            "predictions": results,
            "count": len(results),
            "processing_time": processing_time
        }
        
    except Exception as e:
        print(f"❌ Batch prediction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/model_info")
async def model_info():
    """Get model information"""
    if model is None:
        raise HTTPException(status_code=500, detail="Model not loaded")
    
    return {
        "model_type": "MultiTaskNet",
        "input_size": model.shared[0].in_features,
        "num_banks": model.bank_head[2].out_features,
        "loaded": True
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=API_HOST,
        port=API_PORT,
        workers=API_WORKERS,
        reload=True
    )
