"""
Model export utilities for ONNX and TorchScript
"""

import torch
import torch.onnx
import onnx
import numpy as np
from pathlib import Path
import mlflow

from src.config.standard_config import *
from src.ml.multitask_model import MultiTaskNet

class ModelExporter:
    """Model export utilities"""
    
    def __init__(self, model_path=None):
        self.model_path = model_path or MODELS_DIR / "standard_model.pt"
        self.model = None
        self.load_model()
    
    def load_model(self):
        """Load trained model"""
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model not found at {self.model_path}")
        
        checkpoint = torch.load(self.model_path, map_location='cpu')
        
        self.model = MultiTaskNet(
            input_size=checkpoint['input_size'],
            num_banks=checkpoint['num_banks']
        )
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        
        print(f"✅ Model loaded from {self.model_path}")
    
    def export_onnx(self, output_path=None, input_shape=None):
        """Export model to ONNX format"""
        if output_path is None:
            output_path = MODELS_DIR / "standard_model.onnx"
        
        if input_shape is None:
            input_shape = (1, 6)  # Batch size 1, 6 features
        
        # Create dummy input
        dummy_input = torch.randn(input_shape)
        
        # Export to ONNX
        torch.onnx.export(
            self.model,
            dummy_input,
            output_path,
            export_params=True,
            opset_version=11,
            do_constant_folding=True,
            input_names=['input'],
            output_names=['authenticity', 'bank', 'amount', 'datetime', 'status'],
            dynamic_axes={
                'input': {0: 'batch_size'},
                'authenticity': {0: 'batch_size'},
                'bank': {0: 'batch_size'},
                'amount': {0: 'batch_size'},
                'datetime': {0: 'batch_size'},
                'status': {0: 'batch_size'}
            }
        )
        
        print(f"✅ ONNX model exported to {output_path}")
        
        # Verify ONNX model
        onnx_model = onnx.load(output_path)
        onnx.checker.check_model(onnx_model)
        print("✅ ONNX model verification passed")
        
        return output_path
    
    def export_torchscript(self, output_path=None, input_shape=None):
        """Export model to TorchScript format"""
        if output_path is None:
            output_path = MODELS_DIR / "standard_model.pt"
        
        if input_shape is None:
            input_shape = (1, 6)  # Batch size 1, 6 features
        
        # Create dummy input
        dummy_input = torch.randn(input_shape)
        
        # Trace the model
        traced_model = torch.jit.trace(self.model, dummy_input)
        
        # Save TorchScript model
        traced_model.save(output_path)
        
        print(f"✅ TorchScript model exported to {output_path}")
        
        # Verify TorchScript model
        loaded_model = torch.jit.load(output_path)
        test_output = loaded_model(dummy_input)
        print("✅ TorchScript model verification passed")
        
        return output_path
    
    def export_mlflow(self, model_name="pdf_check_standard"):
        """Export model to MLflow model registry"""
        with mlflow.start_run():
            # Log model
            mlflow.pytorch.log_model(
                self.model,
                "model",
                registered_model_name=model_name
            )
            
            # Log model metadata
            mlflow.log_params({
                'model_type': 'MultiTaskNet',
                'input_size': self.model.shared[0].in_features,
                'num_banks': self.model.bank_head[2].out_features,
                'export_format': 'pytorch'
            })
            
            print(f"✅ Model logged to MLflow: {model_name}")
    
    def benchmark_models(self, input_shape=(1, 6), num_runs=100):
        """Benchmark different model formats"""
        import time
        
        # Create dummy input
        dummy_input = torch.randn(input_shape)
        
        # Benchmark PyTorch model
        torch_times = []
        for _ in range(num_runs):
            start_time = time.time()
            with torch.no_grad():
                _ = self.model(dummy_input)
            torch_times.append(time.time() - start_time)
        
        # Export ONNX model
        onnx_path = self.export_onnx()
        
        # Benchmark ONNX model
        import onnxruntime as ort
        onnx_session = ort.InferenceSession(onnx_path)
        
        onnx_times = []
        for _ in range(num_runs):
            start_time = time.time()
            _ = onnx_session.run(None, {'input': dummy_input.numpy()})
            onnx_times.append(time.time() - start_time)
        
        # Export TorchScript model
        torchscript_path = self.export_torchscript()
        
        # Benchmark TorchScript model
        torchscript_model = torch.jit.load(torchscript_path)
        torchscript_times = []
        for _ in range(num_runs):
            start_time = time.time()
            with torch.no_grad():
                _ = torchscript_model(dummy_input)
            torchscript_times.append(time.time() - start_time)
        
        # Print results
        print("\n📊 Model Benchmark Results:")
        print(f"PyTorch: {np.mean(torch_times)*1000:.2f}ms ± {np.std(torch_times)*1000:.2f}ms")
        print(f"ONNX: {np.mean(onnx_times)*1000:.2f}ms ± {np.std(onnx_times)*1000:.2f}ms")
        print(f"TorchScript: {np.mean(torchscript_times)*1000:.2f}ms ± {np.std(torchscript_times)*1000:.2f}ms")
        
        return {
            'pytorch': torch_times,
            'onnx': onnx_times,
            'torchscript': torchscript_times
        }

def main():
    """Main function to export models"""
    print("🚀 Starting Model Export")
    
    # Initialize exporter
    exporter = ModelExporter()
    
    # Export ONNX model
    onnx_path = exporter.export_onnx()
    
    # Export TorchScript model
    torchscript_path = exporter.export_torchscript()
    
    # Export to MLflow
    exporter.export_mlflow()
    
    # Benchmark models
    benchmark_results = exporter.benchmark_models()
    
    print("✅ Model export completed!")
    print(f"📁 ONNX model: {onnx_path}")
    print(f"📁 TorchScript model: {torchscript_path}")

if __name__ == "__main__":
    main()
