"""Prepare SD 1.5 LCM weights once, streaming one tensor at a time to bound RAM."""
import hashlib
import json
from pathlib import Path

import numpy as np


def _adapter_keys():
    """Map original CompVis UNet blocks to the Diffusers names in the pinned adapter."""
    blocks = {}
    for i in range(4):
        for j in range(2):
            start = f"input_blocks.{3*i+j+1}"
            blocks[start+".0"] = f"down_blocks_{i}_resnets_{j}"
            if i < 3:
                blocks[start+".1"] = f"down_blocks_{i}_attentions_{j}"
        for j in range(3):
            start = f"output_blocks.{3*i+j}"
            blocks[start+".0"] = f"up_blocks_{i}_resnets_{j}"
            if i > 0:
                blocks[start+".1"] = f"up_blocks_{i}_attentions_{j}"
        if i < 3:
            blocks[f"input_blocks.{3*i+3}.0.op"] = f"down_blocks_{i}_downsamplers_0_conv"
            blocks[f"output_blocks.{3*i+2}.{2 if i else 1}.conv"] = f"up_blocks_{i}_upsamplers_0_conv"
    blocks.update({"middle_block.0": "mid_block_resnets_0",
                   "middle_block.1": "mid_block_attentions_0",
                   "middle_block.2": "mid_block_resnets_1"})
    return blocks


BLOCKS = _adapter_keys()
LAYERS = {"in_layers.2": "conv1", "out_layers.3": "conv2",
          "emb_layers.1": "time_emb_proj", "skip_connection": "conv_shortcut"}


def adapter_key(tensor):
    if not tensor.startswith("model.diffusion_model.") or not tensor.endswith(".weight"):
        return None
    path = tensor.removeprefix("model.diffusion_model.").removesuffix(".weight")
    if path in BLOCKS and "samplers" in BLOCKS[path]:
        return "lora_unet_" + BLOCKS[path]
    for prefix, name in BLOCKS.items():
        if path.startswith(prefix + "."):
            layer = path[len(prefix)+1:]
            return "lora_unet_" + name + "_" + LAYERS.get(layer, layer.replace(".", "_"))
    return None


def header(stream):
    length = stream.read(8)
    data = stream.read(int.from_bytes(length, "little"))
    entries = json.loads(data)
    entries.pop("__metadata__", None)
    return length + data, entries


def _weights(lora):
    with lora.open("rb") as f:
        _, entries = header(f)
        data = f.read()
    result = {}
    for name, spec in entries.items():
        start, end = spec["data_offsets"]
        if spec["dtype"] != "F16":
            raise ValueError(f"Unexpected adapter precision for {name}")
        result[name] = np.frombuffer(data, dtype="<f2", count=(end-start)//2,
                                     offset=start).reshape(spec["shape"])
    return result


def fuse(model: Path, lora: Path):
    dest = model.with_suffix(".lcm.safetensors")
    marker = dest.with_suffix(".sha256")
    if dest.exists() and marker.exists():
        with dest.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == marker.read_text():
                print(f"Verified cached {dest.name}", flush=True)
                return

    print(f"Preparing {dest.name}", flush=True)
    weights = _weights(lora)
    pending = {key.removesuffix(".alpha") for key in weights if key.endswith(".alpha")}
    temp = dest.with_suffix(".part")
    with model.open("rb") as src, temp.open("wb") as out:
        raw, entries = header(src)
        out.write(raw)
        for name, spec in sorted(entries.items(), key=lambda item: item[1]["data_offsets"][0]):
            start, end = spec["data_offsets"]
            if src.tell() != len(raw) + start:
                raise ValueError("Invalid checkpoint layout")
            buf = src.read(end - start)
            key = adapter_key(name)
            if key not in pending:
                out.write(buf)
                continue
            pending.remove(key)
            down = weights[key + ".lora_down.weight"]
            up = weights[key + ".lora_up.weight"]
            rank = down.shape[0]
            if spec["dtype"] != "F16" or up.size != up.shape[0]*rank:
                raise ValueError(f"Unexpected layer shape for {key}")
            # LoRA delta = (alpha / rank) * up @ down, including 1x1 up convolutions.
            delta = (up.reshape(-1, rank).astype("f4") @ down.reshape(rank, -1).astype("f4"))
            delta *= float(weights[key + ".alpha"]) / rank
            delta += np.frombuffer(buf, dtype="<f2").reshape(delta.shape)
            out.write(delta.astype("<f2").tobytes())
    if pending or temp.stat().st_size != model.stat().st_size:
        raise ValueError(f"Unmatched LCM layers: {sorted(pending)[:5]}")
    with temp.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    temp.replace(dest)
    marker.write_text(digest)
    print(f"Prepared {dest.name}", flush=True)


if __name__ == "__main__":
    for name in ("vision", "inpaint"):
        fuse(Path(f"/models/{name}.safetensors"), Path("/models/lcm.safetensors"))
