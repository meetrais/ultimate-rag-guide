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
and an inventory position connects a particular product and batch to a location.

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

## How the technologies are used in this implementation

### RDF: represent inventory as connected, typed facts

[Inventory data](inventory.ttl) contains the business facts.
[The ontology](ontology.ttl) defines the vocabulary used by those facts. Both
files use Turtle syntax to serialize RDF triples. Each triple has a subject,
predicate, and object; for example:

```turtle
ex:Batch101Backroom ex:storedAt ex:Cooler1 .
```

Here, the subject is an inventory resource, the predicate is the storage
relationship, and the object is a location resource. The following excerpt from
`inventory.ttl` groups several triples about that same inventory resource:

```turtle
ex:Batch101Backroom a ex:Inventory ;
    rdfs:label "Yogurt backroom inventory" ;
    ex:batchCode "Batch101" ;
    ex:isInventoryOf ex:GreekYogurt ;
    ex:storedAt ex:Cooler1 ;
    ex:quantity 10 ;
    ex:reserved 3 ;
    ex:onHold 3 ;
    ex:expiresAt "2026-12-21T00:00:00Z"^^xsd:dateTime .
```

The snippets use the prefixes declared in the source Turtle files. In Turtle,
`a` is shorthand for `rdf:type`, and semicolons reuse the same subject.
`ex:Inventory` is a class; `ex:Batch101Backroom` is an instance of it.

Relationships such as `storedAt` and `isInventoryOf` link resources.
Properties such as `quantity` and `expiresAt` link a resource to literal
values. Integers and boolean values have datatypes, and the expiry literal is
explicitly typed as `xsd:dateTime` for timestamp comparisons.

Resources are joined by their identifiers. `ex:GreekYogurt` is the same product
in the catalog and both yogurt inventory records, even when different labels
are used to look it up. `rdfs:label` supplies its display name,
`skos:altLabel` supplies aliases, and `ex:sku` supplies its SKU.

In [example.py](example.py), `load_graphs()` parses three separate graphs:

```python
data = Graph().parse(directory / "inventory.ttl", format="turtle")
ontology = Graph().parse(directory / "ontology.ttl", format="turtle")
shapes = Graph().parse(directory / "shapes.ttl", format="turtle")
```

Keeping these separate lets the program validate business records using the
ontology and shapes before building the graph used for retrieval.

### RDFS and OWL: add knowledge that was not explicitly recorded

The ontology defines a class hierarchy with RDFS:

```turtle
ex:DairyProduct a owl:Class ;
    rdfs:subClassOf ex:Product .
```

The inventory file explicitly declares `ex:GreekYogurt a ex:DairyProduct`.
The subclass statement allows the reasoner to add its `ex:Product` membership.
RDFS also defines property domains and ranges. For example, `storedAt` has
domain `Inventory` and range `Location`, describing the types of its subject
and object.

OWL adds an equivalent-class definition for refrigeration:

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

`owl:intersectionOf` combines two conditions: membership in `Product` and
the property value `requiresRefrigeration true`. Yogurt and milk satisfy both
conditions, so the reasoner classifies them as `RefrigeratedProduct`.
Membership in the dairy category alone is not the refrigeration rule.

`build_knowledge_graph()` combines the validated data and schema, then runs
the combined RDFS/OWL 2 RL rules:

```python
graph = ontology + data
graph.bind("ex", EX)
DeductiveClosure(RDFS_OWLRL_Semantics, rdfs_closure=True).expand(graph)
```

Materialization means the inferred triples are added to this in-memory graph.
For yogurt, the resulting graph includes:

```turtle
ex:GreekYogurt a ex:Product .
ex:GreekYogurt a ex:RefrigeratedProduct .
```

These memberships are available to SPARQL even though neither is preasserted
for yogurt in `inventory.ttl`. The command-line `--refrigerated` filter
uses that inferred classification. The source Turtle files remain unchanged.

OWL contributes logical classification here. The date window, available
quantity, and per-product totals are calculated later by Python or SPARQL.

### SHACL: validate records before using them as evidence

[shapes.ttl](shapes.ttl) defines the expected structure of the business data.
`ProductShape`, `InventoryShape`, `CategoryShape`, `SupplierShape`,
and `LocationShape` describe the records checked by pySHACL.

This excerpt from the inventory shape shows two constraints:

```turtle
ex:InventoryShape a sh:NodeShape ;
    sh:targetClass ex:Inventory ;
    sh:property [
        sh:path ex:storedAt ;
        sh:minCount 1 ;
        sh:maxCount 1 ;
        sh:class ex:Location ;
        sh:nodeKind sh:IRI
    ] ;
    sh:property [
        sh:path ex:quantity ;
        sh:minCount 1 ;
        sh:maxCount 1 ;
        sh:datatype xsd:integer ;
        sh:minInclusive 0
    ] .
```

`sh:targetClass` selects inventory instances to check. `sh:path` names a
property being checked. The count constraints require exactly one value:
`storedAt` must reference a location IRI, and `quantity` must be an integer
of at least zero. The full shape also targets subjects using inventory
properties, so a record missing its inventory type can still be checked.

The shapes require:

- A product's SKU, unit, refrigeration flag, one category, and one supplier.
- Each inventory record's product, location, batch code, and expiry timestamp.
- Integer on-hand, reserved, and held quantities, each at least zero.
- Reserved plus held quantities no greater than on-hand quantity.
- Correct relationship target classes and one string label per referenced entity.
- Expiry values typed as `xsd:dateTime` with UTC timezone (`Z` or `+00:00`).

The relationship between the three quantity fields needs a check across
properties. The shape uses a SHACL SPARQL constraint to find violations:

```sparql
SELECT $this WHERE {
    $this ex:quantity ?quantity ; ex:reserved ?reserved ; ex:onHold ?held .
    FILTER (?reserved + ?held > ?quantity)
}
```

Here, `$this` is the inventory resource being validated. For a record with
14 units on hand, 12 reserved, and 3 held, this query returns that resource and
produces a validation failure.

`validate_inventory()` runs pySHACL with the asserted data, ontology, and
shapes:

```python
conforms, _, report = validate(
    data_graph=data,
    shacl_graph=shapes,
    ont_graph=ontology,
    inference="none",
    inplace=False,
)
```

If `conforms` is false, the function raises `ValueError` with the validation
report. The CLI exits with status 2. The report identifies the failing resource,
property or shape, and constraint. Removing an inventory location or making a
quantity negative therefore stops execution before evidence is retrieved.

Validation runs before materializing OWL domain/range inferences. Subclass
declarations in the supplied ontology let dairy products satisfy product
constraints, while missing or wrong types are checked before inference can add
types from property usage.

RDFS/OWL support inference under open-world semantics. SHACL checks required
fields and constraints against the loaded graph. A domain/range statement does
not by itself enforce the required presence of a location.

The single supplier/category cardinalities are demo constraints. Inventory expiry
is repeated per record; these shapes do not validate cross-record batch
consistency or integrate live sales, deliveries, or reservations.

### SPARQL: select connected facts and calculate available inventory

[inventory.rq](inventory.rq) is the fixed retrieval query executed by
`query_inventory()` against the validated, expanded graph. This excerpt
shows its joins and available-quantity calculation:

```sparql
SELECT ?inventory ?productLabel ?categoryLabel ?supplierLabel
       ?locationLabel ?available
WHERE {
    ?inventory a ex:Inventory ;
               ex:isInventoryOf ?product ;
               ex:storedAt ?location ;
               ex:quantity ?quantity ;
               ex:reserved ?reserved ;
               ex:onHold ?held .
    ?product a ex:Product ;
             rdfs:label ?productLabel ;
             ex:belongsTo ?category ;
             ex:suppliedBy ?supplier .
    ?category rdfs:label ?categoryLabel .
    ?supplier rdfs:label ?supplierLabel .
    ?location rdfs:label ?locationLabel .
    BIND (?quantity - ?reserved - ?held AS ?available)
}
```

A variable such as `?product` connects the inventory and product patterns:
both must refer to the same product resource. Similar joins connect category,
supplier, and location records. For yogurt's backroom inventory, this produces
the yogurt name, dairy category, Meadowbrook supplier, cooler location, and
`10 - 3 - 3 = 4` available cups in one result row.

The full query also selects the SKU, unit, batch code, quantities, expiry, and
inferred refrigeration flag. `SELECT DISTINCT` removes duplicate result
rows; each inventory resource remains separate. Two positions of Batch101 are
therefore two results, not an automatically aggregated batch.

CLI filters become typed bindings:

| Input | Query binding | Bound value |
| --- | --- | --- |
| `--product` | `productFilter` | Resolved product IRI |
| `--category` | `categoryFilter` | Resolved category IRI |
| `--supplier` | `supplierFilter` | Resolved supplier IRI |
| `--location` | `locationFilter` | Resolved location IRI |
| `--refrigerated` | `refrigeratedOnly` | Boolean literal |
| `--mode expiring --as-of ... --days ...` | `expiryStart`, `expiryEnd` | UTC timestamp literals calculated in Python |

`resolve_entity()` resolves labels, aliases, SKUs, and local IDs to the
appropriate IRI. The query receives the resulting RDF terms through RDFLib:

```python
graph.query(query, initBindings=bindings)
```

For example, `--product "Greek yogurt"` binds `productFilter` to
`ex:GreekYogurt`. The query applies:

```sparql
FILTER (!BOUND(?productFilter) || ?product = ?productFilter)
```

When no product filter is supplied, that condition does not restrict products.
When both product and location are supplied, both conditions must hold. The
refrigeration filter uses an `EXISTS` check for inferred
`ex:RefrigeratedProduct` membership. Expiry filtering compares each
`expiresAt` timestamp with the bound start and end timestamps.

The query returns structured rows, not relevance scores. `format_evidence()`
renders those rows into cited passages and calculates per-product totals in
Python. `generate_answer()` receives those passages only when generation is
requested; it does not choose the query, validate the data, or perform inference.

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
