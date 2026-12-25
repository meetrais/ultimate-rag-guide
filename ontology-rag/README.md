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

## Understand the technologies through the inventory example

Each technology answers a different question about the same inventory:

| Technology | Purpose | Simple inventory example |
| --- | --- | --- |
| **RDF — Resource Description Framework** | Represents facts as **subject → predicate → object** triples. | `GreekYogurt → type → DairyProduct` and `GreekYogurtBackroomStock → quantity → 10`. |
| **RDFS — RDF Schema** | Defines basic vocabulary, including classes, properties, and class hierarchies. | `DairyProduct` is a subclass of `Product`. Therefore, Greek yogurt is also a `Product`. |
| **OWL — Web Ontology Language** | Expresses richer relationships and logical class definitions so a reasoner can infer facts. | A `Product` with `requiresRefrigeration true` is inferred to be a `RefrigeratedProduct`. |
| **SHACL — Shapes Constraint Language** | Validates whether records meet explicit requirements. | Every inventory position needs exactly one nonnegative integer `quantity`. A missing value or `"ten"` fails validation. |
| **SPARQL** | Retrieves and joins graph facts, including inferred facts. | Find refrigerated stock, its supplier and storage area, then calculate available units. |

For yogurt, **RDF records the facts**, **RDFS establishes product membership**,
**OWL infers refrigeration membership**, and **SHACL checks record quality**.
SPARQL then selects the evidence used to answer the question.

RDF is the underlying data model. RDFS and OWL describe the domain using RDF;
SHACL shapes are also written in RDF. The `.ttl` files use Turtle syntax to
write these statements. They have different roles even though their syntax looks
similar.

The steps below introduce RDF, RDFS, OWL, and SHACL in that learning order.
The **running application validates before it infers**: it loads the local
files, checks the records with SHACL, applies RDFS/OWL reasoning, retrieves with
SPARQL, and optionally generates an answer.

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

## Step 2: RDF — record the inventory facts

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

Read the product and its backroom stock together. This excerpt uses the same
facts as [inventory.ttl](inventory.ttl); the product's remaining fields are
omitted here to focus on the relationships:

```turtle
@prefix ex:   <https://example.org/inventory#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .

# RDF: facts about the catalog product
ex:GreekYogurt a ex:DairyProduct ;
    ex:requiresRefrigeration true ;
    ex:suppliedBy ex:MeadowbrookCreamery .

# RDF: facts about one inventory position for that product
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

The smaller snippets use prefixes declared in the source Turtle files. Later
steps also use `owl:` for `http://www.w3.org/2002/07/owl#` and `sh:` for
`http://www.w3.org/ns/shacl#`.
`ex:Inventory` is a **class**; `ex:GreekYogurtBackroomStock` is one **instance**.
`ex:GreekYogurt` identifies the same product in both yogurt positions, regardless
of its display name or aliases.

At this point, you have recorded facts. The next two steps explain how a
reasoner adds facts that follow from the ontology.

## Step 3: RDFS — define vocabulary and inheritance

RDFS describes classes, properties, and how they relate. In
[ontology.ttl](ontology.ttl), `DairyProduct` is a subclass of `Product`:

```turtle
# RDFS: every dairy product is also a product
ex:DairyProduct a owl:Class ;
    rdfs:subClassOf ex:Product .
```

The data explicitly states `ex:GreekYogurt a ex:DairyProduct`. Applying the
subclass relationship lets the reasoner add:

```turtle
# Inferred; not explicitly recorded for yogurt in inventory.ttl
ex:GreekYogurt a ex:Product .
```

`owl:Class` declares the class in this ontology; `rdfs:subClassOf` expresses
the hierarchy. RDFS also describes property domains and ranges:

```turtle
ex:storedIn rdfs:domain ex:Inventory ;
            rdfs:range ex:StorageArea .
```

Using `storedIn` implies that the subject is an `Inventory` instance and the
object is a `StorageArea` instance. These statements support type inference.
They do not require every inventory position to have a storage area; SHACL
expresses that requirement in Step 5.

The model also distinguishes a class from a business category: `DairyProduct`
is a class, while `RefrigeratedDairy` is a category resource connected to products
by `belongsTo`.

## Step 4: OWL — infer a richer product classification

OWL can express logical definitions beyond a simple class hierarchy. This
example defines a refrigerated product using two conditions:

```text
is a Product AND has requiresRefrigeration true
    → is a RefrigeratedProduct
```

The definition in [ontology.ttl](ontology.ttl) is:

```turtle
# OWL: define refrigerated products by their type and property value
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

`owl:intersectionOf` combines the two conditions. `owl:onProperty` selects
the refrigeration flag, and `owl:hasValue true` specifies its required value.
`owl:equivalentClass` makes this a class definition: matching the conditions
implies membership, and membership implies the conditions.

| Explicit facts and rules | Inferred result |
| --- | --- |
| Yogurt is a `DairyProduct`; `DairyProduct` is a subclass of `Product` | Yogurt is a `Product` |
| Yogurt is a `Product` and has `requiresRefrigeration true` | Yogurt is a `RefrigeratedProduct` |

Milk meets the same conditions. The classification depends on the refrigeration
flag and product membership; belonging to the dairy category alone is not the
rule.

For yogurt, the reasoner adds:

```turtle
# Inferred from product membership and the refrigeration flag
ex:GreekYogurt a ex:RefrigeratedProduct .
```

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
is not automatically false. Reasoning determines what follows from the supplied
facts and definitions. The next step checks whether records satisfy the
application's explicit requirements.

## Step 5: SHACL — validate required fields and values

SHACL checks records against **shapes**, which describe requirements for
selected resources. Open [shapes.ttl](shapes.ttl) and find `InventoryShape`.
This excerpt requires every inventory position to have exactly one nonnegative
integer quantity:

```turtle
# SHACL: validate the structure and value of inventory quantities
ex:InventoryShape a sh:NodeShape ;
    sh:targetClass ex:Inventory ;
    sh:property [
        sh:path ex:quantity ;
        sh:datatype xsd:integer ;
        sh:minCount 1 ;
        sh:maxCount 1 ;
        sh:minInclusive 0
    ] .
```

Read the shape one constraint at a time:

| Constraint | Meaning |
| --- | --- |
| `sh:targetClass ex:Inventory` | Select inventory instances for validation |
| `sh:path ex:quantity` | Check their quantity values |
| `sh:datatype xsd:integer` | Require integer values, such as `10` |
| `sh:minCount 1` | Require at least one value |
| `sh:maxCount 1` | Allow no more than one value |
| `sh:minInclusive 0` | Reject negative quantities |

For `GreekYogurtBackroomStock`, the quantity `10` passes this constraint:

| Quantity data | Result | Reason |
| --- | --- | --- |
| `ex:quantity 10` | Pass | One nonnegative integer |
| No `quantity` statement | Fail | Required value is missing |
| `ex:quantity "ten"` | Fail | A string is not an integer |
| `ex:quantity "10"` | Fail | A plain quoted number is still a string |
| `ex:quantity 10, 12` | Fail | Two distinct values exceed the allowed count |
| `ex:quantity -1` | Fail | The value is below zero |

The full shapes also require product SKU, unit, refrigeration flag, category,
supplier, inventory product, storage area, batch code, and UTC expiry timestamp.
Relationships must point to appropriately typed resources with string labels.
Each inventory position needs exactly one `StorageArea` through `storedIn`.
An IRI is the kind of identifier used for resources such as
`ex:BackroomWalkInCooler`.

The quantity fields have an additional business constraint: **reserved + held
must not exceed on-hand stock**. This requires a SHACL SPARQL constraint that
compares multiple properties. The shape does not calculate availability; the
retrieval query does that in Step 6.

In [example.py](example.py), `validate_inventory()` passes the data, ontology,
and shapes to pySHACL with `inference="none"`. Validation happens **before**
RDFS/OWL rules are materialized. The supplied subclass hierarchy lets dairy
products satisfy product constraints, while validation can still catch missing
types before domain/range inference supplies them.

If validation fails, the CLI exits with status 2 and prints a report identifying
the resource and violated constraint. Reasoning, retrieval, and generation do
not proceed. A passing report means the data meets these shapes; it does not
verify that the fictional counts match physical stock.

**Try it:** In `inventory.ttl`, change only `GreekYogurtDisplayStock`'s reserved
quantity from `5` to `12`, then rerun the yogurt command from Step 1. The record
is rejected because `12 + 3 > 14`. Restore the value to `5` before continuing.

## Step 6: SPARQL — retrieve connected evidence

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

## Step 7: Combine inferred classes with an expiry window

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

## Step 8: Generate a cited answer (optional)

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

## Trace the application from source files to answer

The conceptual learning order above separates each technology's role. The
application executes them in this order:

```mermaid
flowchart LR
    Load[Load data, ontology, and shapes] --> Validate[SHACL validation]
    Validate --> Infer[RDFS and OWL inference]
    Infer --> Retrieve[SPARQL retrieval]
    Retrieve --> Evidence[Prepare cited evidence and totals]
    Evidence --> Generate[Optional answer generation]
```

Use this map to follow the complete flow in [example.py](example.py):

| Order | Function | What to look for |
| --- | --- | --- |
| 1 | `load_graphs()` | Three separate graphs: data, ontology, and shapes |
| 2 | `validate_inventory()` | SHACL checks before reasoning |
| 3 | `build_knowledge_graph()` | Combines data and ontology; materializes inferred triples |
| 4 | `resolve_entity()` / `query_inventory()` | Resolves filters and executes parameterized SPARQL |
| 5 | `format_evidence()` | Cited inventory passages and per-product totals |
| 6 | `generate_answer()` | Optional answer using only retrieved evidence |

The files separate these responsibilities:

| File | What to study or change |
| --- | --- |
| [inventory.ttl](inventory.ttl) | RDF facts about products, suppliers, categories, storage areas, and stock positions |
| [ontology.ttl](ontology.ttl) | RDFS hierarchy and property definitions; OWL refrigeration classification |
| [shapes.ttl](shapes.ttl) | SHACL requirements for fields, types, counts, and quantities |
| [inventory.rq](inventory.rq) | SPARQL joins, filters, and available-quantity calculation |
| [example.py](example.py) | Loading, validation, reasoning, retrieval, totals, and optional generation |

## Practice and verify your understanding

Try these exercises after restoring any edits from Step 5:

1. **Predict a filter result.** Query yogurt with supplier `Harvest Pantry`.
   Expect no matches: that supplier belongs to chickpeas, so the two filters
   cannot both match. Even with `--generate`, an empty result makes no API call.
2. **Observe an ontology inference.** In `inventory.ttl`, change only
   `Chickpeas`' `requiresRefrigeration` value from `false` to `true`. Rerun
   `--refrigerated`: the result now includes the chickpea position, even though
   its category is still Canned goods. Restore the flag to `false` afterward.
3. **Test an expiry boundary.** Run the Step 7 command with `--days 2`.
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
