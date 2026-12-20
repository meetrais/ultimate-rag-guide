# Ontology RAG

A small Python example that uses domain concepts and their relationships to
retrieve evidence before asking OpenAI to generate an answer. It uses a fictional
help desk policy to show how a specific operation inherits a general requirement.

Retrieval runs locally with Python's standard library. Only answer generation
calls OpenAI; no embedding model or vector database is required.

## What is an ontology?

An **ontology** is an explicit model of the concepts in a domain and how they
relate to one another. It gives a system a shared vocabulary and a structure for
interpreting information. An ontology can describe:

- **Concepts:** Things or activities in the domain, such as account recovery,
  MFA reset, and identity verification.
- **Labels and aliases:** Different names for the same concept, such as "MFA
  reset" and "resetting 2FA".
- **Relationships:** Connections with defined meanings, such as an MFA reset
  `is_a` kind of account recovery, and account recovery `requires` identity
  verification.
- **Rules or constraints:** Domain statements that support reasoning or
  validation. This example uses a traversal rule that carries a parent
  concept's requirements to its subtypes.

For example, this small ontology expresses a help desk policy:

```text
MFA reset --is_a--> Account recovery --requires--> Identity verification
```

The ontology describes the meaning and connections between these concepts.
The documents provide the actual policy text and procedures used as evidence
for an answer.

## How does Ontology RAG work?

**Retrieval-augmented generation (RAG)** retrieves relevant information and
supplies it to a language model as context for answering a question.
**Ontology RAG** uses an ontology to guide that retrieval, so the system can
find evidence through explicit domain relationships as well as the words in
the question.

The workflow has two parts:

1. **Prepare the knowledge:** Define the domain concepts and relationships,
   then associate document passages with those concepts. In this example,
   both the ontology and passage tags are written manually in JSON.
2. **Answer a question:** Map the question to concepts, follow relevant
   relationships to expand the search, retrieve supporting passages, and ask
   the language model to answer using those passages with source references.

For "What checks are needed before resetting 2FA?", the system recognizes
MFA reset, follows its account recovery parent, and discovers the identity
verification requirement. It can therefore retrieve an identity checklist even
when that checklist never mentions 2FA.

Ontology RAG can complement keyword or vector retrieval; an ontology does not
require a particular search engine or database. Its usefulness depends on the
coverage and accuracy of the ontology, the document-to-concept mappings, and
the relationships followed during retrieval.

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

## How this example works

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
