#!/usr/bin/env python3
"""
FilterFlash ML Model Integration for Pong u-agent

Persists trained neural network weights to language-agnostic .ff format.
Allows other services (Go, Node.js, Lua) to consume the same trained model.
"""

import struct
import json
from pathlib import Path
from filterflash import FilterFlash, DiscriminantState


class PongModelState:
    """Encapsulates Pong u-agent neural network state"""
    
    def __init__(self):
        # Simple linear model: target_y = w1*ball_y + w2*velocity_y + bias
        self.weights = [0.5, 0.3]  # w1, w2
        self.bias = 0.0
        self.samples = 0
        self.average_error = 0.0
        self.last_targets = []
        self.training_history = []  # Recent (loss, confidence) pairs
        
    def predict(self, ball_y: float, velocity_y: float, height: float) -> dict:
        """Neural network prediction"""
        # Normalize inputs
        norm_y = (ball_y / height) * 2 - 1  # -1 to 1
        norm_vy = velocity_y / (height / 60)  # rough velocity scale
        
        # Linear layer: output = w1*y + w2*vy + bias
        output = (self.weights[0] * norm_y + 
                 self.weights[1] * norm_vy + 
                 self.bias)
        
        # Denormalize back to pixel space
        target_y = ((output + 1) / 2) * height
        
        # Confidence increases with training
        confidence = min(0.95, 0.35 + self.samples * 0.025)
        
        return {
            "target_y": target_y,
            "confidence": confidence,
            "samples": self.samples,
        }
    
    def train_step(self, actual_y: float, predicted_y: float, height: float):
        """Update model weights based on error"""
        error = abs(actual_y - predicted_y)
        self.samples += 1
        
        # Update running average error
        alpha = 1.0 / self.samples  # Exponential moving average
        self.average_error = (1 - alpha) * self.average_error + alpha * error
        
        # Simple gradient descent (minimal update)
        lr = 0.001
        delta = (actual_y - predicted_y) / height
        self.weights[0] += lr * delta * 0.5  # w1 update
        self.weights[1] += lr * delta * 0.3  # w2 update
        self.bias += lr * delta * 0.01        # bias update
        
        # Track history for discriminant
        confidence = min(0.95, 0.35 + self.samples * 0.025)
        self.training_history.append((error, confidence))
        if len(self.training_history) > 100:
            self.training_history.pop(0)
    
    def to_bytes(self) -> bytes:
        """Serialize to binary (for .ff payload)"""
        buf = b''
        
        # Weights (2 x float64)
        for w in self.weights:
            buf += struct.pack('<d', w)
        
        # Bias (float64)
        buf += struct.pack('<d', self.bias)
        
        # Metadata (int32 values)
        buf += struct.pack('<I', self.samples)
        buf += struct.pack('<d', self.average_error)
        
        # Recent targets (variable length)
        buf += struct.pack('<I', len(self.last_targets))
        for t in self.last_targets[-16:]:  # Keep last 16
            buf += struct.pack('<d', t)
        
        return buf
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'PongModelState':
        """Deserialize from binary"""
        model = cls()
        pos = 0
        
        # Weights
        model.weights[0] = struct.unpack_from('<d', data, pos)[0]
        pos += 8
        model.weights[1] = struct.unpack_from('<d', data, pos)[0]
        pos += 8
        
        # Bias
        model.bias = struct.unpack_from('<d', data, pos)[0]
        pos += 8
        
        # Samples
        model.samples = struct.unpack_from('<I', data, pos)[0]
        pos += 4
        
        # Average error
        model.average_error = struct.unpack_from('<d', data, pos)[0]
        pos += 8
        
        # Targets
        target_count = struct.unpack_from('<I', data, pos)[0]
        pos += 4
        model.last_targets = []
        for _ in range(target_count):
            t = struct.unpack_from('<d', data, pos)[0]
            model.last_targets.append(t)
            pos += 8
        
        return model
    
    def to_dict(self) -> dict:
        """Convert to JSON-serializable dict"""
        return {
            "weights": self.weights,
            "bias": self.bias,
            "samples": self.samples,
            "average_error": self.average_error,
            "last_targets": self.last_targets,
        }


class PongModelFF:
    """FilterFlash wrapper for Pong model persistence"""
    
    def __init__(self, model_path: str = "pong_model.ff"):
        self.model_path = Path(model_path)
        self.model = PongModelState()
        self.load()
    
    def load(self):
        """Load model from .ff file or create new"""
        if self.model_path.exists():
            try:
                ff = FilterFlash.import_file(str(self.model_path))
                self.model = PongModelState.from_bytes(ff.payload.content)
                print(f"✓ Loaded model: {self.model.samples} samples")
            except Exception as e:
                print(f"⚠ Failed to load model: {e}. Starting fresh.")
                self.model = PongModelState()
        else:
            print("ℹ New model. Will save after first update.")
    
    def save(self, force=False):
        """Save model to .ff file"""
        # Compute discriminant based on model health
        # Δ = (average_error)² - 4*samples
        # When model is well-trained: samples >> error² → ORDER
        # When training: error and samples balanced → CONSENSUS
        # When untrained: error >> samples → CHAOS
        
        error_squared = self.model.average_error ** 2
        a = 1.0
        b_raw = error_squared - (self.model.samples / 100)  # Scaled
        b = max(0, min(4, b_raw))  # Clamp to [0, 4]
        c = 1.0
        
        # Create FilterFlash artifact
        ff = FilterFlash("pong_u-agent_model")
        ff.set_payload(
            a=a,
            b=b,
            c=c,
            content=self.model.to_bytes()
        )
        
        # Add metadata
        ff.metadata.dependencies = ["pong-common"]
        ff.metadata.policy_tags = ["NOGO_MILESTONE_1", "ML_MODEL", f"SAMPLES_{self.model.samples}"]
        
        # Save
        ff.export(str(self.model_path))
        
        state = ff.verify()
        print(f"✓ Saved model to {self.model_path}")
        print(f"  State: {state.name} | Samples: {self.model.samples} | Error: {self.model.average_error:.4f}")
        
        return ff
    
    def predict(self, ball_y: float, velocity_y: float, height: float) -> dict:
        """Predict target position"""
        result = self.model.predict(ball_y, velocity_y, height)
        result["model_state"] = "TRAINED" if self.model.samples > 50 else "TRAINING"
        return result
    
    def update(self, actual_y: float, predicted_y: float, height: float):
        """Update model weights after prediction"""
        self.model.train_step(actual_y, predicted_y, height)
        
        # Auto-save after every N samples
        if self.model.samples % 10 == 0:
            self.save()
    
    def get_stats(self) -> dict:
        """Get model statistics for monitoring"""
        return {
            "samples": self.model.samples,
            "average_error": round(self.model.average_error, 4),
            "last_targets": [round(t, 2) for t in self.model.last_targets[-5:]],
            "weights": [round(w, 4) for w in self.model.weights],
            "bias": round(self.model.bias, 4),
        }


# ============================================================================
# EXAMPLE: Pong u-agent Integration
# ============================================================================

if __name__ == "__main__":
    print("Pong ML Model Test")
    print("==================\n")
    
    # Create model
    model_ff = PongModelFF("test_pong_model.ff")
    
    # Simulate training
    print("Training on simulated game data...")
    for i in range(20):
        ball_y = 100 + i * 10
        pred = model_ff.predict(ball_y, 5.0, 720)
        
        # Simulate actual outcome (with some noise)
        actual_y = ball_y + 50
        model_ff.update(actual_y, pred["target_y"], 720)
        
        if i % 5 == 0:
            print(f"  Step {i}: {model_ff.get_stats()}")
    
    print("\nFinal model state:")
    print(f"  {model_ff.get_stats()}")
    
    print("\n✓ Model persisted to test_pong_model.ff")
