Knoxy is a centralized document management and knowledge-search platform for organizations.

Its purpose is to help organizations store their documents, automatically extract information from them, organize that information, and search through it whenever employees need it.

### What problem does Knoxy solve?
Imagine a company with 200 employees.

The company has been operating for several years and has accumulated thousands of documents:
- HR policies and employee handbooks.
- Technical documentation.
- Project reports.
- Client contracts.
- Product manuals.
- Meeting notes.
- Financial reports.
- Internal process documentation.
These documents are scattered across different folders, computers, and storage systems.

Now imagine an employee wants to find something specific.

For example:
- What is our company's leave policy?
- Where is the documentation for Project Alpha?
- What does our client agreement say about payment terms?
- Find the technical document explaining our authentication system.

The employee might have to:
1. Open different folders.
2. Search through multiple files.
3. Open documents individually.
4. Read through hundreds of pages.
5. Finally find the required information.

This creates several problems.
Problem	What happens
Scattered documents	Employees don't know where information is stored.
Difficult searching	Finding information inside PDFs and DOCX files takes time.
Duplicate documents	Multiple copies of the same document exist.
No access control	Sensitive documents might be accessible to unauthorized employees.
No organization	Documents become difficult to manage as the company grows.
Poor scalability	Managing thousands or millions of documents becomes difficult.

## Business purpose

To solve the problem of managing organizational knowledge by providing centralized document storage, automatic processing, searchable content, access control, and organization-level data isolation.

Knoxy is designed to solve these problems through one centralized system.

## It provides five major capabilities.

1. Centralized document storage
Organizations can upload their documents to Knoxy.

2. Automatic document processing
This is one of the most important features.

When someone uploads a PDF, Knoxy doesn't simply store the PDF.

It also processes the document in the background.

For example:

Suppose an employee uploads a 100-page PDF called Backend_Architecture.pdf.

Knoxy performs the following operations:
1. Receives the PDF.
2. Stores the original file.
3. Extracts readable text from it.
4. Splits the extracted text into smaller chunks.
5. Stores those chunks in MongoDB.
6. Updates the document status to ready.

Why split documents into chunks?

Because searching through smaller pieces of text is more manageable than repeatedly processing an entire 100-page document.

3. Searchable knowledge
After processing, users can search for information across their organization's documents.

For example, an employee searches:
"How does our authentication system work?"

Knoxy searches its indexed document content and returns relevant documents or matching content.

Instead of manually opening multiple PDFs, employees can find relevant information through one search interface/API.

4. Access control and security
Not everyone in an organization should have the same permissions. This is called multi-tenancy with data isolation.

Knoxy supports three roles:
Role	Permissions
Admin	Manage organization, members, and documents
Editor	Upload and update documents
Viewer	View and search documents

5. Document management
Knoxy also manages the document lifecycle.

It supports:
- Creating and managing documents.
- Updating document details.
- Document versioning.
- Deleting documents.
- Tracking document activities.
- Filtering, sorting, and pagination.
- Preventing duplicate uploads.

# Databases

Each database has a different responsibility.

1. PostgreSQL – Structured information

Stores users, organizations, memberships, document metadata, versions, and audit logs.

2. MongoDB – Extracted document content

Stores extracted text chunks and document-processing results.

3. Redis – Fast operations

Handles caching, rate limiting, background job queues, and other temporary coordination data.

## How does searching work in Knoxy?
1. When this document is uploaded, Knoxy extracts its text and divides it into smaller chunks. These chunks are stored in MongoDB.
The system also maintains searchable text in PostgreSQL using a tsvector and a GIN index

2. User search query is converted into tsquery(Normalize words and prepare search terms)

3. Now query Matches against indexed document content using GIN (PostgreSQL Full-Text Search (FTS): can normalize different word forms using stemming, depending on the language configuration. This is one reason FTS is more suitable for document searching than basic regex.)

tsvector: Processed document content

PostgreSQL converts document text into normalized searchable terms.

For example:

Original text:
The FastAPI application uses JWT authentication.


Conceptually, the processed representation could look like:
'application' 'authent' 'fastapi' 'jwt' 'use'


This representation is called tsvector.

tsquery: Processed user query

The user's query:
How does authentication work?


Can be converted into something conceptually like:
'authent' & 'work'


This is called tsquery.

PostgreSQL compares the two representations using the @@ operator.

For example:
SELECT
    to_tsvector(
        'english',
        'The FastAPI application uses JWT authentication'
    )
    @@
    plainto_tsquery(
        'english',
        'authentication'
    );


The result is:
true

4. Traditional full-text search does not necessarily understand that relationship.
It primarily matches normalized words, not meaning.
Hence we will implement RAG based AI search for it.
---
## Does Knoxy return a chunk or the complete file?
### Approach A: Return matching documents

Suppose three documents contain the search terms. Knoxy returns the matching document records.
The user can then open the original PDF and go through it.

### Approach B: Return matching chunks
Instead of returning only the document, Knoxy returns the specific text portions that matched the search.
This gives users more useful information because they can immediately see why a document matched.
---
# Knoxy Project Plan
Two capabilities:

### Capability A: Knowledge Management API

This is the foundation.
- Organizations and users.
- Authentication and authorization.
- Document upload.
- Document versioning.
- Background processing.
- Document storage.
- Search and filtering using FTS
- Audit logs.

### Capability B: Intelligent Knowledge Assistant

This is an enhancement.
- Embedding generation.
- Vector search.
- Semantic retrieval.
- Hybrid search.
- RAG pipeline.
- LLM-generated answers.
- Source citations.

## The upload process will work like this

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