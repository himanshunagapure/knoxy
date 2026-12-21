from FlagEmbedding import BGEM3FlagModel

print("Loading BGE-M3...", flush=True)

model = BGEM3FlagModel(
    "BAAI/bge-m3",
    use_fp16=False,
    devices="cpu",
)

print("Model loaded.", flush=True)

print("Generating embedding...", flush=True)

result = model.encode(
    ["This is a test sentence for Knoxy."],
    batch_size=1,
    max_length=128,
    return_dense=True,
    return_sparse=False,
    return_colbert_vecs=False,
)

print("Embedding generated.", flush=True)
print("Vector shape:", result["dense_vecs"].shape, flush=True)