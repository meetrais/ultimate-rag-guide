# Ontology RAG

A small Python example that uses domain concepts and their relationships to
retrieve evidence before asking OpenAI to generate an answer. It uses a fictional
help desk policy to show how a specific operation inherits a general requirement.

Retrieval runs locally with Python's standard library. Only answer generation
calls OpenAI; no embedding model or vector database is required.

## Setup

Requires Python 3.10+. For answer generation, use an OpenAI API key whose project
has access to `gpt-4.1-mini`, or edit `model` at the start of `main()`.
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

Install the dependency and run:

```sh
python -m pip install -r ontology-rag/requirements.txt
python ontology-rag/example.py
```

To inspect retrieval without an API key, set `generate_answer = False` in
`main()`. The SDK dependency must still be installed. With generation enabled,
the question and retrieved passages are sent to OpenAI and API usage is billed
to your account.

## How it works

1. **Match:** Map labels and aliases in the question to canonical concept IDs.
   For example, "resetting 2FA" maps to `mfa_reset`.
2. **Expand:** Follow `is_a` links to parent concepts and `requires` links to
   requirements. Here, `mfa_reset is_a account_recovery` and
   `account_recovery requires identity_verification`, so the query expands to
   account recovery and identity verification.
3. **Retrieve:** Compare the expanded concepts with each passage's concept tags.
   Give each direct concept match 3 points and each additional expanded match
   1 point, then return the top three passages with nonzero scores.
4. **Generate:** Send the retrieved passages to the Responses API and request an
   answer with references such as `[identity-checklist]`.

For the default question, "What checks are needed before resetting 2FA?", the
retrieved sources are:

| Source | Why retrieved | Score |
| --- | --- | --- |
| `mfa-procedure` | Direct `mfa_reset` match | 3 |
| `identity-checklist` | Requirement inherited from account recovery | 1 |
| `recovery-policy` | Parent `account_recovery` concept | 1 |

The identity checklist does not mention 2FA. The ontology connects it to the
question. The password and billing passages are excluded: expansion follows
parents and requirements, without visiting siblings or unrelated concepts.

The script prints matched concepts, expansion, passages, scores, and the generated
answer. Scores are a retrieval heuristic, not confidence estimates. If no concept
or passage matches, it stops before calling OpenAI.

## Try your own domain

Edit `question`, `top_k`, `model`, and `generate_answer` at the start of `main()`.
For example, try `question = "What happens if I forgot password?"` to retrieve the
password procedure and its inherited recovery requirements.

- `ontology.json` defines canonical concept IDs, labels, aliases, parent concepts
  (`is_a`), and requirements (`requires`). Every relationship target must be an
  existing concept ID.
- `documents.json` contains small, manually prepared passages with unique source
  IDs and concept tags. Use existing concept IDs for the tags. Keep general
  requirements in separate passages so ontology expansion can retrieve them.

This is a lightweight JSON ontology with two explicit traversal rules, rather
than a full OWL reasoner. It follows requirements recursively and visits each
concept once. It does not infer descendants, detect inconsistent domain rules,
or perform logical consistency checking. Phrase matching recognizes only the
supplied labels and aliases, so add aliases for new wording. Document tagging is
manual, and a small `top_k` can omit relevant requirements. Generated answers and
citations still need review. The fictional policy is sample data.

## Verify locally

These tests exercise concept matching, inheritance, retrieval, and generation
with a mocked API client; they do not make API calls:

```sh
python -m unittest discover -s ontology-rag -p "test_*.py"
```

References: [OpenAI Responses API quickstart](https://developers.openai.com/api/docs/quickstart)
and [W3C OWL primer](https://www.w3.org/TR/owl2-primer/) for richer ontology models.
