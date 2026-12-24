# Learn Ontology RAG step by step

Follow one question through a working Python example:

> How much Greek yogurt is available, who supplies it, and where is it stored?

This guide uses fictional Whole Foods inventory dated **2026-12-20**. All
products, suppliers, quantities, and storage areas are teaching data. Validation,
reasoning, and retrieval run locally without an API key. Generating a
natural-language answer with OpenAI is optional.

## What makes this Ontology RAG?

An **ontology** defines a domain's shared vocabulary and logical relationships.
Here it defines what a product, supplier, category, storage area, and inventory
position mean, how they connect, and how a refrigerated product is classified.

The **data** contains individual facts: Greek yogurt is a dairy product, its
supplier is Meadowbrook Creamery, and some stock is in a backroom cooler.
Together, the ontology and these facts form a **knowledge graph**. Reasoning can
add facts implied by the ontology, such as classifying yogurt as refrigerated.

**Retrieval-augmented generation (RAG)** gives a language model retrieved
evidence before it answers. This application queries the graph, turns matching
facts into evidence, and optionally supplies that evidence to a language model.
It uses structured graph queries rather than text embeddings or similarity search.

The parts have distinct jobs:

| Part | Question it answers | File |
| --- | --- | --- |
| Ontology | What types and relationships exist? What classifications follow? | [ontology.ttl](ontology.ttl) |
| Inventory facts | Which products and stock positions exist in this snapshot? | [inventory.ttl](inventory.ttl) |
| Validation rules | Are the records complete and valid for this application? | [shapes.ttl](shapes.ttl) |
| Retrieval query | Which connected facts match the requested filters? | [inventory.rq](inventory.rq) |
| Application | How do we load, validate, infer, retrieve, and prepare an answer? | [example.py](example.py) |

Follow the steps in order: run the example, understand its records, validate
them, infer classifications, retrieve evidence, filter by expiry, and optionally
generate a cited answer.

## Step 1: Run your first inventory query

Use **Python 3.10 or newer**. Run all shell commands in this guide from the
repository root.

Create a virtual environment if you do not already have one:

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

Install the dependencies and run a query:

```sh
python -m pip install -r ontology-rag/requirements.txt
python ontology-rag/example.py --product "Greek yogurt"
```

The program reports successful validation and reasoning, then prints **two
inventory positions** and their evidence. Look for these values:

| Source ID | Storage area | On hand | Reserved | On hold | Available |
| --- | --- | ---: | ---: | ---: | ---: |
| `GreekYogurtDisplayStock` | Dairy display case | 14 | 5 | 3 | 6 cups |
| `GreekYogurtBackroomStock` | Backroom walk-in cooler | 10 | 3 | 3 | 4 cups |

Both positions contain organic Greek yogurt, belong to the Refrigerated dairy
category, and connect to Meadowbrook Creamery as supplier. Their combined
availability is **10 cups**.

The calculation is:

```text
available = on hand - reserved - on hold
display:   14 - 5 - 3 = 6 cups
backroom:  10 - 3 - 3 = 4 cups
total:      6 + 4     = 10 cups
```

Reserved and held units are separate, non-overlapping subsets of on-hand stock.
SPARQL calculates availability for each position; Python adds the selected
positions per product. A language model is not needed for either calculation.

## Step 2: Understand the inventory model and RDF facts

A **product** is a catalog item. An **inventory position** is stock for one
product and batch in one **storage area**: a place within the store where stock
is displayed or stored, such as a display case, backroom cooler, or grocery aisle.
Batch101 has two positions because the same yogurt batch is stored on display
and in the backroom. Batch code and expiry are recorded on each position.

Inventory IDs describe the product and stock position, such as
`GreekYogurtBackroomStock`. Storage-area IDs describe the area, such as
`BackroomWalkInCooler`. The batch code remains a separate field, so both yogurt
positions can refer to `Batch101` without making the batch and position the same
resource.

The ontology defines four core relationships:

```mermaid
flowchart LR
    Inventory[Inventory position] -->|ex:isInventoryOf| Product
    Inventory -->|ex:storedIn| StorageArea
    Product -->|ex:belongsTo| Category
    Product -->|ex:suppliedBy| Supplier
```

For the backroom yogurt, these links connect `GreekYogurtBackroomStock` to
`GreekYogurt` and `BackroomWalkInCooler`, then connect the product to
`RefrigeratedDairy` and `MeadowbrookCreamery`. The identifiers let a query join
all those records.

**RDF (Resource Description Framework)** represents a fact as a triple:
**subject, predicate, object**. This line in [inventory.ttl](inventory.ttl)
says that the backroom position is stored in the cooler:

```turtle
ex:GreekYogurtBackroomStock ex:storedIn ex:BackroomWalkInCooler .
```

Here, `GreekYogurtBackroomStock` is the subject, `storedIn` is the relationship
(predicate), and `BackroomWalkInCooler` is the object.

The `.ttl` files use **Turtle**, a readable syntax for RDF. Here is the full
backroom inventory record:

```turtle
ex:GreekYogurtBackroomStock a ex:Inventory ;
    rdfs:label "Greek yogurt backroom stock" ;
    ex:batchCode "Batch101" ;
    ex:isInventoryOf ex:GreekYogurt ;
    ex:storedIn ex:BackroomWalkInCooler ;
    ex:quantity 10 ;
    ex:reserved 3 ;
    ex:onHold 3 ;
    ex:expiresAt "2026-12-21T00:00:00Z"^^xsd:dateTime .
```

Read the syntax as follows:

| Syntax | Meaning in this record |
| --- | --- |
| `ex:` | Prefix for `https://example.org/inventory#`; these IDs do not require network requests |
| `a` | Shorthand for `rdf:type`: this resource is an instance of `Inventory` |
| `;` | Continue describing the same subject with another predicate and object |
| `rdfs:label` | Human-readable name |
| `ex:BackroomWalkInCooler` | Identifier of another resource |
| `10` or `"Batch101"` | Literal values, rather than links to other resources |
| `^^xsd:dateTime` | Datatype declaring that the quoted value is a timestamp |

The snippets use prefixes declared at the top of the Turtle files.
`ex:Inventory` is a **class**; `ex:GreekYogurtBackroomStock` is one **instance**.
`ex:GreekYogurt` identifies the same product in both yogurt positions, regardless
of its display name or aliases.

## Step 3: Validate the facts with SHACL

Before using records as evidence, the application checks them with **SHACL
(Shapes Constraint Language)**, which expresses graph data constraints. Open
[shapes.ttl](shapes.ttl) and find `InventoryShape`.

For example, this property constraint requires each inventory position to have
exactly one storage area, represented by an identifier whose resource is a
`StorageArea`:

```turtle
sh:property [
    sh:path ex:storedIn ;
    sh:minCount 1 ;
    sh:maxCount 1 ;
    sh:class ex:StorageArea ;
    sh:nodeKind sh:IRI
] ;
```

`sh:path` chooses the property. `sh:minCount` and `sh:maxCount` set the allowed
number of values. An IRI is the kind of identifier used for resources such as
`ex:BackroomWalkInCooler`.

The complete shapes also require:

- Product SKU, unit, refrigeration flag, one category, and one supplier.
- Inventory product, storage area, batch code, and UTC expiry timestamp.
- Nonnegative integers for on-hand, reserved, and held quantities.
- Reserved plus held quantities no greater than on-hand stock.
- Appropriate entity types and one string label per referenced entity.

In [example.py](example.py), `validate_inventory()` passes the data, ontology,
and shapes to pySHACL with `inference="none"`. Validation happens **before**
RDFS/OWL rules are materialized. The supplied subclass hierarchy lets dairy
products satisfy product constraints, while validation can still catch missing
types before domain/range inference supplies them.

If validation fails, the CLI exits with status 2 and prints a report identifying
the resource and violated constraint. Reasoning, retrieval, and generation do
not proceed.

**Try it:** In `inventory.ttl`, change only `GreekYogurtDisplayStock`'s reserved
quantity from `5` to `12`, then rerun the yogurt command from Step 1. The record
is rejected because `12 + 3 > 14`. Restore the value to `5` before continuing.

## Step 4: Infer additional classifications with RDFS and OWL

Validation checks whether records meet constraints. **Reasoning** adds facts
that logically follow from existing facts and ontology definitions.

First, **RDFS (RDF Schema)** defines a class hierarchy in
[ontology.ttl](ontology.ttl):

```turtle
ex:DairyProduct a owl:Class ;
    rdfs:subClassOf ex:Product .
```

The data explicitly states `ex:GreekYogurt a ex:DairyProduct`. The hierarchy
lets the reasoner infer that yogurt is also a `Product`.

Next, **OWL (Web Ontology Language)** defines `RefrigeratedProduct` as
equivalent to the intersection of `Product` and a restriction requiring
`requiresRefrigeration true`:

```turtle
ex:RefrigeratedProduct a owl:Class ;
    rdfs:subClassOf ex:Product ;
    owl:equivalentClass [
        a owl:Class ;
        owl:intersectionOf (
            ex:Product
            [ a owl:Restriction ;
              owl:onProperty ex:requiresRefrigeration ;
              owl:hasValue true ]
        )
    ] .
```

Read the definition as: a product whose refrigeration flag is true is a
refrigerated product. `owl:intersectionOf` requires both conditions.

| Explicit facts and rules | Inferred result |
| --- | --- |
| Yogurt is a `DairyProduct`; `DairyProduct` is a subclass of `Product` | Yogurt is a `Product` |
| Yogurt is a `Product` and has `requiresRefrigeration true` | Yogurt is a `RefrigeratedProduct` |

Milk meets the same conditions. The classification depends on the refrigeration
flag and product membership; belonging to the dairy category alone is not the
rule.

`build_knowledge_graph()` combines the ontology and validated data, then uses
the OWL-RL library to add inferred triples to the in-memory graph:

```python
graph = ontology + data
graph.bind("ex", EX)
DeductiveClosure(RDFS_OWLRL_Semantics, rdfs_closure=True).expand(graph)
```

This uses RDFS and **OWL 2 RL**, a rule-based profile of OWL. It does not run a
complete OWL DL reasoner. The source files remain unchanged.

**Checkpoint:** Run the following command. You should get three positions:
the two yogurt positions and the milk display position.

```sh
python ontology-rag/example.py --refrigerated
```

This flag queries inferred `RefrigeratedProduct` membership. That membership is
not explicitly written on yogurt or milk in `inventory.ttl`.

RDFS/OWL describe logical implications under an open-world view: a missing fact
is not automatically false. SHACL supplies the application's explicit
requirements. For example, declaring `storedIn`'s range as `StorageArea` can infer
a target's type; it does not require every inventory position to have a storage
area.

## Step 5: Retrieve connected evidence with SPARQL

**SPARQL** queries RDF graphs. Open [inventory.rq](inventory.rq) to see the
query executed by `query_inventory()`.

This simplified excerpt shows the main joins and calculation; the source file
contains the prefixes, additional fields, and filters:

```sparql
SELECT ?inventory ?productLabel ?supplierLabel ?storageAreaLabel ?available
WHERE {
    ?inventory a ex:Inventory ;
               ex:isInventoryOf ?product ;
               ex:storedIn ?storageArea ;
               ex:quantity ?quantity ;
               ex:reserved ?reserved ;
               ex:onHold ?held .
    ?product a ex:Product ;
             rdfs:label ?productLabel ;
             ex:suppliedBy ?supplier .
    ?supplier rdfs:label ?supplierLabel .
    ?storageArea rdfs:label ?storageAreaLabel .
    BIND (?quantity - ?reserved - ?held AS ?available)
}
```

Variables start with `?`. Reusing `?product` connects an inventory position to
its product record; reusing `?supplier` connects that product to its supplier's
name. `BIND` calculates a value for each matching position. The complete query
also joins the category and returns batch, SKU, unit, expiry, and inferred
refrigeration status.

### Narrow the results

Retrieve only the yogurt on display:

```sh
python ontology-rag/example.py --product "Greek yogurt" --storage-area "front dairy case"
```

Expected: **one position**, `GreekYogurtDisplayStock`, with **6 available cups**.
Filters combine with **AND**: a record must match both product and storage area.
The displayed total therefore covers only the selected position.

Try other filters independently:

| Command after `python ontology-rag/example.py` | Expected selection |
| --- | --- |
| `--supplier "Meadowbrook"` | Two yogurt positions and one milk position |
| `--category "dairy products"` | Two yogurt positions and one milk position |
| `--storage-area "backroom cooler"` | Backroom yogurt only: 4 available cups |
| `--product "WFM-DEMO-CHK-001"` | Chickpeas only: 75 available cans |
| No flags | All four positions; separate totals of 10 cups, 30 cartons, and 75 cans |

### How a name becomes a query filter

`resolve_entity()` matches an exact label, alias (`skos:altLabel`), SKU, or local
resource ID, ignoring case. For example, `Greek yogurt`, `Greek yoghurt`,
`WFM-DEMO-YOG-001`, and `GreekYogurt` resolve to `ex:GreekYogurt`. This is not
fuzzy matching: unknown or ambiguous names produce an error.

The program passes that RDF identifier through RDFLib's `initBindings`, rather
than inserting input into query text:

```python
graph.query(query, initBindings=bindings)
```

The query returns structured rows, without relevance scores. `format_evidence()`
turns each row into a passage with its inventory source ID, such as
`[GreekYogurtDisplayStock]`. It also creates `[total-GreekYogurt]`, a
Python-calculated total referencing the contributing positions. Products and
units stay separate.

## Step 6: Combine inferred classes with an expiry window

Now ask a more specific question:

> Which refrigerated inventory positions expire within three days of the snapshot?

```sh
python ontology-rag/example.py --mode expiring --refrigerated --as-of 2026-12-20 --days 3
```

Python calculates UTC start and end timestamps. SPARQL applies both the
refrigerated-class filter and this timestamp condition:

```sparql
FILTER (?expiresAt >= ?expiryStart && ?expiresAt <= ?expiryEnd)
```

The interval is **2026-12-20T00:00:00Z through 2026-12-23T00:00:00Z,
inclusive**. It is exactly 72 hours; it does not include the rest of December 23.

Expected results:

| Batch | Positions | Expiry (UTC) | Available total |
| --- | --- | --- | --- |
| Batch101 | Yogurt display and backroom | 2026-12-21 00:00:00 | 10 cups |
| Batch102 | Milk display | 2026-12-23 00:00:00 | 30 cartons |

Milk matches because the upper endpoint is inclusive. Chickpeas are outside the
window and are not classified as refrigerated in the loaded graph.

The default `--as-of` is the fixed snapshot date, **not today's date**.
Already-expired timestamps are excluded. `--days 0` matches only the starting
midnight, and `--mode inventory` applies no expiry filter. OWL supplies the
classification; Python and SPARQL handle the date logic.

## Step 7: Generate a cited answer (optional)

So far, all processing has been local. Add `--generate` to send the generated
question and retrieved evidence to OpenAI. The script uses the Responses API
and its configured default model is `gpt-4.1-mini`; `--model` selects another.

Set your API key in PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
```

Or on macOS/Linux:

```sh
export OPENAI_API_KEY="your-api-key"
```

Then run:

```sh
python ontology-rag/example.py --product "Greek yogurt" --generate
```

An answer might say:

> There are 10 available cups of organic Greek yogurt: 6 in the dairy display
> case [GreekYogurtDisplayStock] and 4 in the backroom walk-in cooler
> [GreekYogurtBackroomStock]. Both are supplied by Meadowbrook Creamery
> [GreekYogurtDisplayStock] [GreekYogurtBackroomStock].

The wording can vary. Check that each claim agrees with its cited evidence.
The instructions ask the model to use only the supplied facts and totals,
preserve units, cite source IDs, and acknowledge missing information.

The CLI flags determine retrieval and the program constructs a question from
them. The model does not translate arbitrary questions into SPARQL, select a
query, validate records, or infer classes. Invalid data or empty retrieval
results skip generation. API usage is billed to your account.

## Step 8: Trace the code and practice

Use this map to follow the complete flow in [example.py](example.py):

| Order | Function | What to look for |
| --- | --- | --- |
| 1 | `load_graphs()` | Three separate graphs: data, ontology, and shapes |
| 2 | `validate_inventory()` | SHACL checks before reasoning |
| 3 | `build_knowledge_graph()` | Combines data and ontology; materializes inferred triples |
| 4 | `resolve_entity()` / `query_inventory()` | Resolves filters and executes parameterized SPARQL |
| 5 | `format_evidence()` | Cited inventory passages and per-product totals |
| 6 | `generate_answer()` | Optional answer using only retrieved evidence |

Try these exercises after restoring any edits from Step 3:

1. **Predict a filter result.** Query yogurt with supplier `Harvest Pantry`.
   Expect no matches: that supplier belongs to chickpeas, so the two filters
   cannot both match. Even with `--generate`, an empty result makes no API call.
2. **Observe an ontology inference.** In `inventory.ttl`, change only
   `Chickpeas`' `requiresRefrigeration` value from `false` to `true`. Rerun
   `--refrigerated`: the result now includes the chickpea position, even though
   its category is still Canned goods. Restore the flag to `false` afterward.
3. **Test an expiry boundary.** Run the Step 6 command with `--days 2`.
   Expect only the two yogurt positions: the milk expiry is after the new cutoff.

Check the unchanged sample with the existing local test suite:

```sh
python -m unittest discover -s ontology-rag -p "test_*.py"
```

[test_example.py](test_example.py) checks validation failures, inferred types,
joins, combined filters, expiry boundaries, totals, and generation with a mocked
API client. The tests make no API calls.

## Troubleshooting and scope

| Symptom | What to check |
| --- | --- |
| `ModuleNotFoundError` | Activate the environment where you installed `requirements.txt` |
| `Expected one Product ... found 0` | Use an exact supported label, alias, SKU, or local ID; check `inventory.ttl` |
| `SHACL validation failed` | Read the reported resource and constraint; restore any practice edits |
| No inventory positions match | Check combined filters and the explicit expiry interval |
| Generation fails | Check your API key and access to the model passed through `--model` |

This is a static, read-only teaching snapshot. Its shapes require one category
and supplier per product; these are sample application constraints. They do not
check consistency of repeated batch expiry values across positions. Reasoning
does not prove arbitrary ontology consistency, and generated answers still need
review. Totals cover selected positions only, and the program does not connect
to live stock systems or place replenishment orders.
