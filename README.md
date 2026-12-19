# Ultimate guide for various RAG techniques

This repository provides implementation guides for Retrieval-Augmented Generation (RAG) techniques. RAG combines retrieved information with a language model to generate responses grounded in relevant sources.

## Vector RAG

Represents documents and queries as vector embeddings, then retrieves semantically similar document chunks to inform the model's response. Useful for searching unstructured text when relevant content uses different wording from the query.

Try the [simple Python example](vector-rag/README.md) to embed a document, retrieve relevant chunks, and generate an answer with source references.

## Ontology RAG

Uses a formal model of domain concepts, relationships, and rules to guide retrieval. Useful when consistent terminology and domain-specific constraints are important for finding and interpreting information.

Try the [simple Python example](ontology-rag/README.md) to map question terminology to concepts, retrieve passages using inherited requirements, and generate an answer with source references.

## Graph RAG

Retrieves information from a graph of entities and their relationships, providing connected facts as context for generation. Useful for questions that require connecting information across multiple entities or sources.

## Context RAG

Enriches document chunks with surrounding or document-level context before retrieval. This helps preserve meaning that may be lost when documents are split into smaller chunks, improving the relevance of retrieved information.
