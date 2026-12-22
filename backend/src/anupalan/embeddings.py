"""Turns text into vectors with a small multilingual model that runs locally.

Download the model once with `python -m anupalan.embeddings`. Scans never download anything.
"""

from functools import cache

import numpy as np
import onnxruntime
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
DIMENSIONS = 384
MAX_TOKENS = 512
THREADS = 6
"""More made it slower on a 22-thread laptop."""


@cache
def _load(local_files_only: bool = True) -> tuple[Tokenizer, onnxruntime.InferenceSession]:
    def path(name: str) -> str:
        return hf_hub_download(MODEL, name, revision=REVISION, local_files_only=local_files_only)

    tokenizer = Tokenizer.from_file(path("tokenizer.json"))
    tokenizer.enable_truncation(MAX_TOKENS)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = THREADS
    session = onnxruntime.InferenceSession(path("onnx/model.onnx"), options, providers=["CPUExecutionProvider"])
    return tokenizer, session


def _embed(texts: list[str]) -> list[list[float]]:
    tokenizer, session = _load()
    encoded = tokenizer.encode_batch(texts)
    mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
    inputs = {"input_ids": np.array([e.ids for e in encoded], dtype=np.int64), "attention_mask": mask}
    if any(i.name == "token_type_ids" for i in session.get_inputs()):
        inputs["token_type_ids"] = np.zeros_like(mask)
    states = session.run(None, inputs)[0]
    mean = (states * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
    return (mean / np.linalg.norm(mean, axis=1, keepdims=True)).tolist()


# The model was trained with these prefixes.
def embed_passages(texts: list[str]) -> list[list[float]]:
    return [vector for i in range(0, len(texts), 16) for vector in _embed([f"passage: {t}" for t in texts[i : i + 16]])]


def embed_query(text: str) -> list[float]:
    return _embed([f"query: {text}"])[0]


if __name__ == "__main__":
    _load(local_files_only=False)
    print(f"{MODEL} is ready.")
