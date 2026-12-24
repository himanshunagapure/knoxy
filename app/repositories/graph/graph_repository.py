"""
All Cypher lives here. Every node and relationship carries org_id.

(:Document)-[:HAS_CHUNK]->(:Chunk)-[:MENTIONS]->(:Entity)
(:Entity)-[:RELATED {type, chunk_id}]->(:Entity)
"""
from app.core.neo4j import run_query


def ensure_constraints() -> None:
    for name, label, fields in (
        ("entity_key", "Entity", "n.org_id, n.key"),
        ("chunk_key", "Chunk", "n.org_id, n.id"),
        ("document_key", "Document", "n.org_id, n.id"),
    ):
        run_query(
            f"CREATE CONSTRAINT {name} IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE ({fields}) IS UNIQUE"
        )
    run_query("CREATE INDEX entity_org IF NOT EXISTS FOR (e:Entity) ON (e.org_id)")


def delete_document_graph(org_id: str, document_id: str) -> None:
    # Relationships sourced from this document, then its chunks and node.
    run_query(
        "MATCH (:Entity {org_id: $org_id})-[r:RELATED {document_id: $doc}]->() DELETE r",
        org_id=org_id, doc=document_id,
    )
    run_query(
        "MATCH (d:Document {org_id: $org_id, id: $doc}) "
        "OPTIONAL MATCH (d)-[:HAS_CHUNK]->(c:Chunk) DETACH DELETE c, d",
        org_id=org_id, doc=document_id,
    )
    # Entities no chunk mentions any more.
    run_query(
        "MATCH (e:Entity {org_id: $org_id}) WHERE NOT (:Chunk)-[:MENTIONS]->(e) "
        "DETACH DELETE e",
        org_id=org_id,
    )


def save_batch(org_id, document_id, version, title,
               chunks, entities, mentions, relations) -> None:
    base = {"org_id": org_id, "doc": document_id, "version": version}
    # Save the Document & its Chunks
    run_query(
        "MERGE (d:Document {org_id: $org_id, id: $doc}) "
        "SET d.title = $title, d.version = $version "
        "WITH d UNWIND $chunks AS row "
        "MERGE (c:Chunk {org_id: $org_id, id: row.id}) "
        "SET c.document_id = $doc, c.version = $version, c.chunk_index = row.index "
        "MERGE (d)-[:HAS_CHUNK]->(c)",
        title=title, chunks=chunks, **base,
    )
    # Save Entities (Concepts / People / Things)
    run_query(
        "UNWIND $entities AS row "
        "MERGE (e:Entity {org_id: $org_id, key: row.key}) "
        "ON CREATE SET e.name = row.name, e.type = row.type, e.terms = row.terms "
        "ON MATCH SET e.terms = e.terms + [t IN row.terms WHERE NOT t IN e.terms]",
        entities=entities, org_id=org_id,
    )
    # Link Chunks to Entities (MENTIONS) so you know which text chunk mentions which entity.
    run_query(
        "UNWIND $mentions AS row "
        "MATCH (c:Chunk {org_id: $org_id, id: row.chunk_id}) "
        "MATCH (e:Entity {org_id: $org_id, key: row.key}) "
        "MERGE (c)-[:MENTIONS]->(e)",
        mentions=mentions, org_id=org_id,
    )
    # Link Entities to Each Other (RELATED)
    run_query(
        "UNWIND $relations AS row "
        "MATCH (a:Entity {org_id: $org_id, key: row.source}) "
        "MATCH (b:Entity {org_id: $org_id, key: row.target}) "
        "MERGE (a)-[r:RELATED {type: row.type, chunk_id: row.chunk_id}]->(b) "
        "SET r.org_id = $org_id, r.document_id = $doc, r.version = $version",
        relations=relations, **base,
    )


def find_entity_keys(org_id: str, normalized_question: str, limit: int = 10) -> list[str]:
    rows = run_query(
        "MATCH (e:Entity {org_id: $org_id}) "
        "WHERE any(t IN e.terms WHERE $question CONTAINS t) "
        "RETURN e.key AS key LIMIT $limit",
        org_id=org_id, question=normalized_question, limit=limit,
    )
    return [row["key"] for row in rows]


def expand(org_id: str, keys: list[str], limit: int = 100) -> list[dict]:
    """Relationships within 2 hops of the starting entities, nearest first."""
    return run_query(
        "MATCH p = (s:Entity)-[:RELATED*1..2]-(:Entity) "
        "WHERE s.org_id = $org_id AND s.key IN $keys "
        "AND all(x IN relationships(p) WHERE x.org_id = $org_id) "
        "UNWIND relationships(p) AS r "
        "WITH r, min(length(p)) AS hops "
        "RETURN startNode(r).name AS source, r.type AS relation, "
        "endNode(r).name AS target, r.chunk_id AS chunk_id, hops "
        "ORDER BY hops LIMIT $limit",
        org_id=org_id, keys=keys, limit=limit,
    )
