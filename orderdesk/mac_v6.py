"""Apply the Colab adapter to the cached quantized Qwen base on Apple Silicon."""

import json

from .model import CONFIG, MLXPlanner
from .store import ROOT
from .v6 import V6Planner


class MacV6Planner(V6Planner):
    name = "Qwen 3B + LoRA v6 (MLX 4-bit)"

    def __init__(self):
        path = ROOT / ".runtime/v6"
        if not (path / "metrics.json").exists():
            raise FileNotFoundError(
                "Install the v6 archive with scripts/check_v6.py ARCHIVE --install"
            )
        import mlx.core as mx
        from mlx_lm.tuner.lora import LoRALinear

        MLXPlanner.__init__(self)
        cfg = json.loads((path / "adapter_config.json").read_text())
        weights = mx.load(str(path / "adapter_model.safetensors"))
        for i in cfg["layers_to_transform"]:
            attention = self.model.layers[i].self_attn
            for key in cfg["target_modules"]:
                base = getattr(attention, key)
                layer = LoRALinear.from_base(base, r=cfg["r"], scale=cfg["lora_alpha"] / cfg["r"])
                prefix = f"base_model.model.model.layers.{i}.self_attn.{key}.lora_"
                # PEFT stores [out, in]. MLX multiplies row vectors on the left.
                for side in "AB":
                    matrix = weights.pop(prefix + side + ".weight").T
                    attr = "lora_" + side.lower()
                    if matrix.shape != getattr(layer, attr).shape:
                        raise ValueError("Unexpected adapter shape for " + prefix + side)
                    setattr(layer, attr, matrix)
                setattr(attention, key, layer)
        if weights:
            raise ValueError("Unmapped v6 tensors")
        self.model.eval()
        meta = json.loads((ROOT / "artifacts/colab-v3.json").read_text())
        self.labels, self.system = meta["labels"], meta["system"]
        self.choices = mx.array(
            [self.tokenizer.encode(c, add_special_tokens=False)[0] for c in "ABCDEF"]
        )
        settings = json.loads((path / "metrics.json").read_text())
        self.configure(settings["temperature"], settings["threshold"])
        self.config.update(CONFIG)

    def predict(self, message):
        import mlx.core as mx

        tokens = self.tokenizer.apply_chat_template(
            [{"role": "system", "content": self.system}, {"role": "user", "content": message}],
            tokenize=True,
            add_generation_prompt=True,
        )
        scores = self.model(mx.array([tokens]))[0, -1, self.choices].astype(mx.float32)
        probs = mx.softmax(scores / self.temperature)
        return self.labels[mx.argmax(probs).item()], mx.max(probs).item()
