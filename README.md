# Ultimate guide for various RAG techniques

This repository provides explanations and sample implementations of Retrieval-Augmented Generation (RAG) techniques.

## What is RAG?

Retrieval-Augmented Generation (RAG) is a way to give a language model relevant information from external sources before it generates an answer. An application searches its knowledge sources, selects useful passages or facts, and includes them alongside the user's question in the model's input.

This helps an application answer questions using information such as company handbooks, product documentation, research papers, or support articles. The sources can contain private information or recent updates that the model may not have learned during training. Source identifiers can also help users trace an answer back to its evidence.

For example, when someone asks, "How many days do I have to return a product?", a RAG application retrieves the relevant return-policy passage and asks the model to answer using that passage. If the policy changes, updating the searchable source makes the new information available for future requests.

## How does RAG work?

A typical RAG pipeline has two stages: preparing the knowledge sources and answering questions.

1. **Prepare the sources:** Collect documents or other data, extract their content, and split long documents into smaller passages called chunks. Keep useful metadata, such as document titles and source identifiers.
2. **Build a searchable index:** Organize the content for retrieval. Depending on the technique, this can use keyword indexes, vector embeddings, ontology concepts, graph relationships, or a combination of these.
3. **Retrieve relevant evidence:** When a question arrives, search the index and select the passages or facts most relevant to it. Some pipelines filter or rerank the results to improve the evidence supplied to the model.
4. **Augment the input:** Combine the question, retrieved evidence, and instructions into the model's input. Instructions can ask the model to use the supplied evidence, cite sources, and acknowledge missing information.
5. **Generate the answer:** The language model uses this input to produce a response. The application can display the answer together with its supporting sources.

Source preparation and indexing usually happen before questions are asked and repeat when the underlying data changes. Retrieval and generation happen for each question.

The quality of a RAG answer depends on both retrieval and generation. Missing, outdated, or irrelevant evidence can lead to poor answers, and a model can still make mistakes when useful evidence is available. RAG helps ground responses, but answers and citations still need evaluation.

The techniques below use different ways to organize and retrieve that evidence.

## Naive RAG

Uses a basic retrieve-then-generate pipeline: split documents into chunks, index them, retrieve the chunks most relevant to a question, and pass them to the language model. Useful as a starting point for RAG applications and a baseline for evaluating more advanced techniques.

## Multi-Query RAG

Generates several variations of the user's question, retrieves evidence for each variation, and combines the results while removing duplicates. Useful when a single query may miss relevant information because of differences in wording or perspective.

## Hybrid Search RAG

Combines keyword search with semantic vector search, then merges or reranks the results before generation. Useful when retrieval needs to match both exact terms, such as product codes or names, and passages that express the same meaning in different words.

## Self-RAG

Uses model-driven reflection to decide when retrieval is needed and assess the relevance of retrieved evidence, the support for generated claims, and the quality of an answer. Useful when an application needs to adapt retrieval and generation based on these assessments, though model judgments still require evaluation.

## Corrective RAG

Evaluates the quality of retrieved evidence and takes corrective action when it is weak or irrelevant, such as refining retrieval or searching additional sources. Useful when the initial search may return incomplete or unreliable context for answering a question.

## GraphRAG

Retrieves information from a graph of entities and their relationships, providing connected facts as context for generation. Useful for questions that require connecting information across multiple entities or sources.

## Agentic RAG

Uses an agent to choose retrieval tools or sources, inspect results, and decide whether further searches are needed before answering. Useful for tasks that require flexible retrieval across multiple systems or several rounds of investigation.

## Multi-Hop RAG

Retrieves evidence in multiple dependent steps, using information found in one step to guide the next search. Useful for questions whose answers require connecting facts across documents, such as finding a company's founder and then retrieving that person's birthplace.

## Vector RAG

Represents documents and queries as vector embeddings, then retrieves semantically similar document chunks to inform the model's response. Useful for searching unstructured text when relevant content uses different wording from the query.

Try the [simple Python example](vector-rag/README.md) to embed a document, retrieve relevant chunks, and generate an answer with source references.

## Ontology RAG

Uses a formal model of domain concepts, relationships, and rules to guide retrieval. Useful when consistent terminology and domain-specific constraints are important for finding and interpreting information.

Try the [Python example](ontology-rag/README.md) using fictional Whole Foods inventory to model RDF facts, validate them with SHACL, infer classifications with RDFS/OWL, and retrieve inventory and upcoming expiries with SPARQL. Optional answer generation adds source references.

## Context RAG

Enriches document chunks with surrounding or document-level context before retrieval. This helps preserve meaning that may be lost when documents are split into smaller chunks, improving the relevance of retrieved information.
