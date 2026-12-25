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

## Understand the inventory model

A **product** is a catalog item, such as `GreekYogurt`. An **inventory position**
is stock for one product and batch in one **storage area** within the store.
For example, `GreekYogurtBackroomStock` connects the yogurt product to
`BackroomWalkInCooler` and records its quantities and expiry.

The same yogurt batch, `Batch101`, has two positions: display and backroom.
Each position has its own quantities. The batch code and expiry are recorded
on both positions; the batch code is a literal value, not a separate graph
resource in this example.

```mermaid
flowchart LR
    Inventory[Inventory position] -->|isInventoryOf| Product
    Inventory -->|storedIn| StorageArea[Storage area]
    Product -->|belongsTo| Category
    Product -->|suppliedBy| Supplier
```

The product carries its category, supplier, and unit (`cups` for yogurt). The
inventory position carries its storage area, batch code, on-hand quantity,
reserved quantity, held quantity, and expiry timestamp.

## What each technology contributes

Each technology answers a different question about the same inventory:

| Technology | Purpose | Simple inventory example |
| --- | --- | --- |
| **RDF (Resource Description Framework)** | Records facts as **subject → predicate → object** triples. | `GreekYogurtBackroomStock → quantity → 10` records 10 units on hand. |
| **RDFS (RDF Schema)** | Defines vocabulary and class hierarchies. | `DairyProduct` is a subclass of `Product`, so yogurt is also a product. |
| **OWL (Web Ontology Language)** | Defines richer logical relationships and classifications. | A `Product` with `requiresRefrigeration true` is classified as a `RefrigeratedProduct`. |
| **SHACL (Shapes Constraint Language)** | Checks required fields, types, counts, and values. | Inventory needs exactly one nonnegative integer `quantity`; a missing value or `"ten"` fails. |
| **SPARQL** | Queries connected facts and calculates values. | Find yogurt stock, its supplier and storage area, and available units. |

RDF is the underlying data model. RDFS and OWL describe the domain using RDF;
SHACL shapes are also written in RDF. The `.ttl` files use Turtle syntax to
write these statements. They have different roles even though their syntax looks
similar.

## How the application runs

The application validates source records before adding inferred facts:

```mermaid
flowchart LR
    Load[Load local files] --> Validate[SHACL validation]
    Validate --> Infer[RDFS and OWL inference]
    Infer --> Retrieve[SPARQL retrieval]
    Retrieve --> Evidence[Cited evidence and totals]
    Evidence --> Generate[Optional answer generation]
```

The learning steps below explain RDF, RDFS, OWL, and SHACL separately. That
teaching order differs from the execution order shown above. Without
`--generate`, the script stops after printing the retrieved evidence and totals.

Read the concepts and command examples first. Step 8 contains the environment
setup and first query; complete that setup before trying the other commands
or exercises.

## Step 1: RDF — record the inventory facts

RDF represents each fact as a **subject, predicate, object** triple. Read the
product and its backroom stock together in this excerpt from
[inventory.ttl](inventory.ttl). The product's remaining fields are omitted:

```turtle
@prefix ex:   <https://example.org/inventory#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .

# RDF: facts about the catalog product
ex:GreekYogurt a ex:DairyProduct ;
    ex:unit "cups" ;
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

For the triple `ex:GreekYogurtBackroomStock ex:quantity 10`:

- **Subject:** `GreekYogurtBackroomStock`, the inventory position.
- **Predicate:** `quantity`, the on-hand quantity property.
- **Object:** `10`, an integer literal.

This records **10 cups on hand**, using the product's `unit "cups"`. With 3
reserved and 3 held, **4 cups are available**. The RDF fact stores the on-hand
count; the application calculates availability later.

In Turtle, `a` means `rdf:type`, and `;` continues describing the same subject.
`Inventory` is a class; `GreekYogurtBackroomStock` is an instance of it.
`storedIn` links to another resource, while `quantity` links to a literal value.
`rdfs:label` supplies a display name, and `^^xsd:dateTime` gives the expiry
literal its timestamp datatype.

`ex:` expands to the inventory namespace declared above; these identifiers do
not require network requests. Later snippets also use `owl:` for
`http://www.w3.org/2002/07/owl#` and `sh:` for `http://www.w3.org/ns/shacl#`.
Their prefixes are declared in the source files.

## Step 2: RDFS — define vocabulary and inheritance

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
expresses that requirement in Step 4.

The model also distinguishes a class from a business category: `DairyProduct`
is a class, while `RefrigeratedDairy` is a category resource connected to products
by `belongsTo`.

## Step 3: OWL — infer a richer product classification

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

Milk meets the same conditions. The classification depends on the refrigeration
flag and product membership. The dairy category label does not determine this
classification.

For yogurt, the reasoner adds:

```turtle
# Inferred from product membership and the refrigeration flag
ex:GreekYogurt a ex:RefrigeratedProduct .
```

`build_knowledge_graph()` applies RDFS and **OWL 2 RL**, a rule-based profile of
OWL, using the OWL-RL library. It adds inferred triples to the in-memory graph
and leaves the source files unchanged.

**Checkpoint:** Run the following command. You should get three positions:
the two yogurt positions and the milk display position.

```sh
python ontology-rag/example.py --refrigerated
```

This flag queries inferred `RefrigeratedProduct` membership. That membership is
not explicitly written on yogurt or milk in `inventory.ttl`.

## Step 4: SHACL — validate required fields and values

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

`sh:targetClass` selects inventory instances, and `sh:path` selects their quantity
property. `sh:datatype` requires an integer. Together, `sh:minCount 1` and
`sh:maxCount 1` require exactly one value; `sh:minInclusive 0` rejects negatives.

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
Relationships must reference appropriately typed resources with string labels.
For example, each position needs exactly one `StorageArea` through `storedIn`.

The quantity fields have an additional business constraint: **reserved + held
must not exceed on-hand stock**. This requires a SHACL SPARQL constraint that
compares multiple properties. The shape does not calculate availability; the
retrieval query does that in Step 5.

`validate_inventory()` checks the source data with pySHACL, using the supplied
ontology and shapes. The ontology's subclass declarations let dairy products
satisfy product constraints without first materializing RDFS/OWL rules.

On failure, the CLI exits with status 2 and reports the resource and violated
constraint. It stops before reasoning, retrieval, or generation. A passing
report means the records meet these shapes; it does not verify physical counts.

**Try it after Step 8:** In `inventory.ttl`, change only
`GreekYogurtDisplayStock`'s reserved quantity from `5` to `12`, then rerun the
yogurt command from Step 8. The record is rejected because `12 + 3 > 14`.
Restore the value to `5` before continuing.

## Step 5: SPARQL — retrieve connected evidence

**SPARQL** queries RDF graphs. Open [inventory.rq](inventory.rq) to see the
query executed by `query_inventory()`.

This simplified excerpt shows the main joins and calculation; the source file
contains the prefixes, additional fields, and filters:

```sparql
PREFIX ex: <https://example.org/inventory#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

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
resource ID, ignoring case. For example, `Greek yogurt` and
`WFM-DEMO-YOG-001` both resolve to `ex:GreekYogurt`. Unknown or ambiguous names
produce an error. The program passes resolved RDF terms to the fixed query
through RDFLib's `initBindings`; it does not insert input into query text.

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

The retrieval pipeline runs locally. Adding `--generate` sends the generated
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

## Step 8: Run your first inventory query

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
inventory positions** and their evidence. The quantities below are in cups:

| Source ID | Storage area | On hand | Reserved | On hold | Available |
| --- | --- | ---: | ---: | ---: | ---: |
| `GreekYogurtDisplayStock` | Dairy display case | 14 | 5 | 3 | 6 cups |
| `GreekYogurtBackroomStock` | Backroom walk-in cooler | 10 | 3 | 3 | 4 cups |

Both positions refer to organic Greek yogurt. The product belongs to the
Refrigerated dairy category and is supplied by Meadowbrook Creamery. The two
positions have **10 available cups** in total.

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

## Explore the implementation

| File | What to study or change |
| --- | --- |
| [inventory.ttl](inventory.ttl) | RDF facts about products, suppliers, categories, storage areas, and stock positions |
| [ontology.ttl](ontology.ttl) | RDFS hierarchy and property definitions; OWL refrigeration classification |
| [shapes.ttl](shapes.ttl) | SHACL requirements for fields, types, counts, and quantities |
| [inventory.rq](inventory.rq) | SPARQL joins, filters, and available-quantity calculation |
| [example.py](example.py) | Loading, validation, reasoning, retrieval, totals, and optional generation |

In `example.py`, start with `build_knowledge_graph()`, which loads and validates
the sources before reasoning. Then follow `query_inventory()`,
`format_evidence()`, and, when requested, `generate_answer()`.

## Practice and verify your understanding

Try these exercises after completing Step 8 and restoring any edits from Step 4:

1. **Predict a filter result.** Query yogurt with supplier `Harvest Pantry`.
   Expect no matches: that supplier supplies chickpeas in this data, so both
   filters cannot match the same product. An empty result skips generation.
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
check consistency of repeated batch expiry values across positions. Totals cover
selected positions only. The program does not connect to live stock systems or
place replenishment orders.

RDFS/OWL use open-world semantics: a missing fact is not automatically false.
SHACL checks the explicit requirements defined for this application. The OWL 2
RL reasoner here does not perform complete OWL DL consistency checking, and
generated answers and citations still need review.
