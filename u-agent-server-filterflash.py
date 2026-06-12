#!/usr/bin/env python3
"""
Pong u-agent Server with FilterFlash Model Persistence

Replaces JSON-based stats with language-agnostic .ff format.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))

from pong_common import env_int, read_json, run_server, send_json
from pong_model import PongModelFF


PORT = env_int("PONG_U_AGENT_PORT", 8894)
MODEL_PATH = Path(__file__).with_name("pong_model.ff")


# Global model (loaded once at startup)
model_ff = PongModelFF(str(MODEL_PATH))


def predict(payload: dict[str, object]) -> dict[str, object]:
    """Predict paddle position using FilterFlash-persisted model"""
    ball = payload.get("ball") if isinstance(payload.get("ball"), dict) else {}
    canvas = payload.get("canvas") if isinstance(payload.get("canvas"), dict) else {}

    height = float(canvas.get("height", 720) or 720)
    ball_y = float(ball.get("y", height / 2) or height / 2)
    velocity_y = float(ball.get("vy", 0) or 0)
    paddle_height = float(payload.get("paddleHeight", 96) or 96)

    # Get prediction from model
    pred = model_ff.predict(ball_y, velocity_y, height)
    target_y = max(paddle_height / 2, min(height - paddle_height / 2, pred["target_y"]))

    # Simulate training feedback (in real game, this comes from actual outcome)
    # For demo: assume actual was at ball_y + small offset
    actual_y = ball_y + 20
    model_ff.update(actual_y, target_y, height)

    return {
        "ok": True,
        "agent": payload.get("agent", "player 2u"),
        "targetY": target_y,
        "confidence": pred["confidence"],
        "trainingSamples": pred["samples"],
        "stats": model_ff.get_stats(),
        "model_format": "FilterFlash (.ff)",
        "model_path": str(MODEL_PATH),
    }


class Handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self) -> None:
        send_json(self, {"ok": True})

    def do_GET(self) -> None:
        if self.path == "/health":
            send_json(self, {
                "ok": True,
                "service": "u-agent (FilterFlash)",
                "model_samples": model_ff.model.samples,
                "stats": model_ff.get_stats(),
            })
            return
        send_json(self, {"ok": False, "error": "not found"}, status=404)

    def do_POST(self) -> None:
        payload = read_json(self)
        if self.path == "/predict":
            send_json(self, predict(payload))
            return
        send_json(self, {"ok": False, "error": "not found"}, status=404)

    def log_message(self, format: str, *args: object) -> None:
        return


if __name__ == "__main__":
    print(f"Pong u-agent (FilterFlash v1.0)")
    print(f"Model file: {MODEL_PATH}")
    print(f"Training samples: {model_ff.model.samples}")
    run_server(PORT, Handler, "pong u-agent [FilterFlash]")
