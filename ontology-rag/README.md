# Ontology RAG with RDF, OWL, SHACL, and SPARQL

A Python example that models fictional Whole Foods inventory as RDF, validates
it with SHACL, infers knowledge with RDFS/OWL, and retrieves evidence with SPARQL.
OpenAI can then summarize the retrieved facts with source references.

All SKUs, suppliers, quantities, locations, and expiry timestamps are invented
teaching data. The snapshot date is **2026-12-20**. Retrieval, validation, and
reasoning run locally. Generation is optional and requires an OpenAI API key.

## What is an ontology?

An **ontology** defines the types of things in a domain, the properties that
connect them, and logical statements about them. Individual records instantiate
that vocabulary: Greek yogurt is a product, Meadowbrook Creamery is a supplier,
and a inventory position connects a particular product and batch to a location.

The core model keeps these four relationships:

```mermaid
flowchart LR
    Product -->|belongs to| Category
    Product -->|supplied by| Supplier
    Inventory -->|is inventory of| Product
    Inventory -->|stored at| Location
```

| Relationship | RDF property |
| --- | --- |
| Product belongs to Category | `ex:belongsTo` |
| Product supplied by Supplier | `ex:suppliedBy` |
| Inventory is inventory of Product | `ex:isInventoryOf` |
| Inventory stored at Location | `ex:storedAt` |

**Product** identifies the catalog item. **Inventory** is an inventory position for
one product and batch at one location, with on-hand, reserved, and held
quantities. Batch101 has two positions: yogurt on display and yogurt in the
backroom. The batch code and expiry are repeated on these positions.

The namespace `ex:` is `https://example.org/inventory#`. These identifiers
name local graph resources; the program does not fetch those URLs.

## What each technology does

| Technology | Purpose | Implemented inventory example |
| --- | --- | --- |
| [RDF](https://www.w3.org/RDF/) | Represent facts as subject-predicate-object triples | `ex:Batch101Backroom ex:storedAt ex:Cooler1` |
| [RDFS](https://www.w3.org/TR/rdf-primer/) | Define class hierarchies and property domains/ranges | `DairyProduct rdfs:subClassOf Product` |
| [OWL](https://www.w3.org/OWL/) | Define logical classifications and infer knowledge | A product with `requiresRefrigeration true` is inferred to be a `RefrigeratedProduct` |
| [SHACL](https://www.w3.org/TR/shacl/) | Check graph data against explicit constraints | Every inventory position has one location and nonnegative quantities |
| [SPARQL](https://www.w3.org/TR/sparql11-query/) | Query and join graph facts | Find inventory positions whose expiry timestamps fall within a three-day window |

RDF is serialized as Turtle (`.ttl`). RDFLib loads and queries the graph,
[OWL-RL](https://pypi.org/project/owlrl/) materializes RDFS/OWL 2 RL inferences,
and [pySHACL](https://github.com/RDFLib/pySHACL) validates the data.

OWL reasoning uses the [OWL 2 RL profile](https://www.w3.org/TR/owl2-profiles/#OWL_2_RL).
The example does not run a complete OWL DL reasoner or prove arbitrary ontology
consistency.

## How does Ontology RAG work?

**Retrieval-augmented generation (RAG)** supplies retrieved evidence to a language
model before it answers. In this example, the ontology gives the evidence a
shared structure, and inferred classes make additional facts available to queries.

The implementation runs these stages:

1. **Load:** Read the ontology, inventory, and SHACL shapes from local Turtle
   files.
2. **Validate:** Check asserted inventory against the shapes. Invalid input
   stops processing with a SHACL report before reasoning, retrieval, or generation.
3. **Infer:** Combine inventory and ontology, then materialize RDFS/OWL 2 RL
   entailments in memory.
4. **Retrieve:** Execute the fixed SPARQL query with typed parameter bindings for
   product, category, supplier, location, refrigeration, and optional expiry bounds.
5. **Prepare evidence:** Render each selected inventory position with a source ID.
   SPARQL calculates available quantity; Python totals selected positions per
   product, keeping units separate.
6. **Generate, optionally:** Send only the question and selected evidence to
   OpenAI and ask for an answer citing those source IDs.

The query flags control retrieval. The program generates a question describing
those flags; it does not translate arbitrary natural-language questions into
SPARQL.

## Setup and run

Requires Python 3.10+. From the repository root, create an environment if needed:

```sh
python -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```sh
source .venv/bin/activate
```

Install the dependencies and retrieve yogurt inventory:

```sh
python -m pip install -r ontology-rag/requirements.txt
python ontology-rag/example.py --product "Greek yogurt"
```

No API key is needed for these commands. With no filters, the script selects all
four inventory positions. It prints validation/reasoning status, the query scope,
retrieved evidence, and calculated totals.

## Example: product, supplier, category, and location

The yogurt query follows `isInventoryOf` to the product, `belongsTo` to its
category, `suppliedBy` to its supplier, and `storedAt` to each location.

| Inventory position | Batch | Location | On hand | Reserved | Held | Available |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `Batch101Display` | Batch101 | Dairy Case A | 14 | 5 | 3 | 6 cups |
| `Batch101Backroom` | Batch101 | Walk-in Cooler B | 10 | 3 | 3 | 4 cups |

Both positions refer to organic Greek yogurt in Refrigerated dairy, supplied by
Meadowbrook Creamery. They contribute **10 available cups** in total.

Available quantity is `on hand - reserved - on hold`, evaluated in SPARQL.
Reserved and held quantities are disjoint subsets of on-hand quantity.

Evidence citations such as `[Batch101Display]` identify graph inventory resources.
The derived `[total-GreekYogurt]` passage contains the Python-calculated total
and references the contributing positions.

Filters combine as an intersection. To retrieve only yogurt on the sales floor:

```sh
python ontology-rag/example.py --product "Greek yogurt" --location "front dairy case"
```

This returns only `Batch101Display` and totals **6 cups**. Sharing a supplier,
category, or location does not bring milk into a yogurt query.

Other lookups:

```sh
python ontology-rag/example.py --supplier "Meadowbrook"
python ontology-rag/example.py --category "dairy products"
python ontology-rag/example.py --location "backroom cooler"
python ontology-rag/example.py --product "WFM-DEMO-CHK-001"
```

Names match exact labels, aliases, SKUs, or local RDF IDs, ignoring case. Unknown
or ambiguous names produce an error. Values are passed through RDFLib's
`initBindings`; user input is not interpolated into SPARQL text.

## Example: inferred refrigerated products expiring within three days

```sh
python ontology-rag/example.py --mode expiring --refrigerated --as-of 2026-12-20 --days 3
```

The asserted data types yogurt and milk as `DairyProduct`. RDFS/OWL reasoning
adds their `Product` membership and uses the OWL equivalent-class definition
to infer `RefrigeratedProduct` from `Product` membership plus
`requiresRefrigeration true`. These inferred classifications are queried by
`--refrigerated`; they are not prewritten product types in the inventory file.

Python calculates two UTC timestamp bounds and binds them to the SPARQL query.
The query filters with:

```sparql
FILTER (?expiresAt >= ?expiryStart && ?expiresAt <= ?expiryEnd)
```

For the command above, the interval is **2026-12-20T00:00:00Z through
2026-12-23T00:00:00Z, inclusive**. This is exactly 72 hours; it does not include
the rest of December 23. Already-expired timestamps fall outside the interval.
`--days 0` selects only expiry timestamps exactly at the starting midnight.

The result contains three positions from two batch codes:

| Batch | Selected positions | Expiry timestamp | Available |
| --- | --- | --- | --- |
| Batch101 | Yogurt display and backroom | 2026-12-21T00:00:00Z | 10 cups |
| Batch102 | Milk display | 2026-12-23T00:00:00Z | 30 cartons |

Chickpeas are outside the window and are not classified as refrigerated in the
loaded graph. The CLI defaults to the fixed snapshot date, not today's date,
so this example remains reproducible. Pass another `--as-of YYYY-MM-DD` to
change the window. In `inventory` mode there is no expiry filter.

Date arithmetic stays in Python and timestamp comparisons stay in SPARQL. OWL
describes classifications. Replenishment decisions and authorized order actions
belong in application rules using current data; this example only reads inventory.

## What SHACL checks

The shapes require:

- A product's SKU, unit, refrigeration flag, one category, and one supplier.
- Each inventory position's product, location, batch code, and expiry timestamp.
- Integer on-hand, reserved, and held quantities, each at least zero.
- Reserved plus held quantities no greater than on-hand quantity.
- Correct relationship target classes and one string label per referenced entity.
- Expiry values typed as `xsd:dateTime` with UTC timezone (`Z` or `+00:00`).

Validation runs before materializing OWL domain/range inferences, with
`inference="none"` and the ontology supplied to pySHACL. Subclass declarations
let dairy products satisfy product constraints. A missing type or wrong
relationship target is reported before domain/range inference can add a type.

RDFS/OWL support inference under open-world semantics. SHACL checks required
fields and constraints against the loaded graph. For example, an OWL property
domain does not itself reject an inventory position missing its location.

The single supplier/category cardinalities are demo constraints. Inventory expiry
is repeated per position; this example does not validate cross-position batch
consistency or integrate live sales, deliveries, or reservations.

## Generate a cited answer

Generation uses OpenAI's Responses API and defaults to `gpt-4.1-mini`.
Set a key with access to that model, or select another with `--model`.

PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
```

macOS/Linux:

```sh
export OPENAI_API_KEY="your-api-key"
```

Then add `--generate` to a retrieval command:

```sh
python ontology-rag/example.py --product "Greek yogurt" --generate
```

Only the generated question and selected evidence are sent to OpenAI; API usage
is billed to your account. Invalid data or empty query results skip generation.
Answers and citations still need review. Totals describe only selected positions.

## Files and customization

| File | What to edit |
| --- | --- |
| `ontology.ttl` | Classes, core relationships, datatype properties, and OWL classification |
| `inventory.ttl` | Product/category/supplier/location entities, inventory positions, quantities, and expiry |
| `shapes.ttl` | Required fields, types, cardinalities, and quantity constraints |
| `inventory.rq` | SPARQL joins, filters, ordering, and available-quantity calculation |
| `example.py` | Loading, validation, reasoning, parameter bindings, totals, and optional generation |
| `test_example.py` | Local checks and mocked generation |

The Turtle files replace the previous JSON ontology and text passages. Evidence
is rendered directly from SPARQL results, so quantity calculations and retrieved
facts use the same RDF data.

## Verify locally

With the environment activated:

```sh
python -m unittest discover -s ontology-rag -p "test_*.py"
```

Tests cover inferred classifications, SHACL failures, relationship joins,
combined filters, exact expiry boundaries, per-product totals, local execution,
and generation with a mocked API client. They do not make API calls.
