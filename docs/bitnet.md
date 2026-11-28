[← Studio](../README.md) · [All docs](README.md)

# Self-hosted BitNet

Large hosted AI models handle new questions well but cost money every time.
BitNet is a small model you run yourself, on an ordinary CPU, for work
Studio has seen before.

## How it works

- Studio sorts each question by meaning. Known questions reuse a cached plan,
  familiar ones go to BitNet, and new ones go to the large model.
- If BitNet fails, the large model takes over.
- Questions that come up often and score well join what BitNet handles.
- BitNet is trained separately on past runs. A GPU is recommended for
  training.

![Cache, BitNet or the large model](images/learned-scope-routing.png)

Recording runs does not train BitNet by itself. A trained model must be set
up and served first.

[Full technical reference](reference/bitnet.md)
