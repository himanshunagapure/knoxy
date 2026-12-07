
The upload process will work like this

```mermaid

flowchart TD
    A["Client uploads file"] --> B["FastAPI validates request"]
    B --> C["Check file extension and content"]
    C --> D["Check 20 MB limit"]
    D --> E["Create document in PostgreSQL"]
    E --> F["Save file locally"]
    F --> G["Create document version"]
    G --> H["Commit PostgreSQL transaction"]
    H --> I["Return document response"]

```