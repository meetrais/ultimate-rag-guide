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

## Vector RAG

Represents documents and queries as vector embeddings, then retrieves semantically similar document chunks to inform the model's response. Useful for searching unstructured text when relevant content uses different wording from the query.

Try the [simple Python example](vector-rag/README.md) to embed a document, retrieve relevant chunks, and generate an answer with source references.

## Ontology RAG

Uses a formal model of domain concepts, relationships, and rules to guide retrieval. Useful when consistent terminology and domain-specific constraints are important for finding and interpreting information.

Try the [Python example](ontology-rag/README.md) using fictional Whole Foods inventory to model RDF facts, validate them with SHACL, infer classifications with RDFS/OWL, and retrieve inventory and upcoming expiries with SPARQL. Optional answer generation adds source references.

## Graph RAG

Retrieves information from a graph of entities and their relationships, providing connected facts as context for generation. Useful for questions that require connecting information across multiple entities or sources.

## Context RAG

Enriches document chunks with surrounding or document-level context before retrieval. This helps preserve meaning that may be lost when documents are split into smaller chunks, improving the relevance of retrieved information.
