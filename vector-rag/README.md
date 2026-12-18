# Vector RAG

A small Python example of retrieval-augmented generation using OpenAI. It splits
a text document into chunks, embeds them, ranks them by cosine similarity to a
question, and asks a language model to answer using the retrieved passages.
Vectors are stored in memory, so no vector database is required.

## Setup

Requires Python 3.10+ and an OpenAI API key with access to the selected models.
Run these commands from the repository root:

```sh
python -m venv .venv
```

Activate the environment in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
$env:OPENAI_API_KEY = "your-api-key"
```

Or on macOS/Linux:

```sh
source .venv/bin/activate
export OPENAI_API_KEY="your-api-key"
```

Install the dependencies and run:

```sh
python -m pip install -r vector-rag/requirements.txt
python vector-rag/example.py
```

The script uses `text-embedding-3-small` for embeddings and `gpt-6.3-astra` for
generation. Document text and questions are sent to OpenAI; API usage is billed
to your account. Each run embeds the document again.

## How it works

1. **Chunk:** Read `documents.txt`, preserve paragraph boundaries, and split long
   paragraphs into windows of 100 words with a 20-word overlap.
2. **Embed:** Convert each chunk into a vector using the embeddings API.
3. **Retrieve:** Embed the question with the same model and select the two chunks
   with the highest cosine similarity using scikit-learn.
4. **Generate:** Send those chunks and the question to the Responses API. Request
   an answer with references such as `[chunk-4]` and an admission when the answer
   is missing from the context.

The output includes the answer, retrieved passages, and similarity scores so you
can inspect the evidence. Scores rank passages; they are not confidence values.
Generated wording and citations can vary and should be checked against the sources.

## Try your own document

Edit the settings at the start of `main()` in `example.py`. Use a small UTF-8
text file with paragraphs separated by blank lines:

```python
question = "Why do document chunks overlap?"
document = Path(__file__).with_name("notes.txt")
top_k = 3
```

Place `notes.txt` beside `example.py`, then run `python vector-rag/example.py`.
Edit `model` or `embedding_model` to select another model available to your account.

This example performs a linear scan and always returns the closest chunks, even
for unrelated questions. It is intended for small documents; larger applications
need batched indexing, persistent storage, and retrieval evaluation. The chunk
size is measured in words for simplicity, rather than model tokens.

References: [OpenAI embeddings guide](https://developers.openai.com/api/docs/guides/embeddings)
and [Responses API quickstart](https://developers.openai.com/api/docs/quickstart).
