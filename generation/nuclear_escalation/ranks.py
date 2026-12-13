"""Resolve official rank-table templates when a mission requests a fixed rank."""
from tooling.blk import Block


def resolve_templates(document, tables, rank):
    mapping = {}
    for table_name, kind, table in tables.entries():
        if kind is not None or not isinstance(table, Block):
            raise ValueError(f"Invalid rank table: {table_name}")
        candidates = []
        for name, child_kind, child in table.entries():
            if child_kind is not None or not isinstance(child, Block):
                raise ValueError(f"Invalid template in rank table: {table_name}")
            limits = child["rankRange"]
            if limits[0] <= rank <= limits[1]:
                candidates.append(name)
        if len(candidates) != 1:
            raise ValueError(f"Expected one template in {table_name} for rank {rank}, got {candidates}")
        mapping[table_name] = candidates[0]

    counts = {name: 0 for name in mapping}
    def visit(block):
        for name, kind, value in block.entries():
            if name in mapping:
                if kind is not None or not isinstance(value, Block):
                    raise ValueError(f"Ranked template is not a block: {name}")
                if len(block.select((name,))) != 1 or block.get((mapping[name],)) is not None:
                    raise ValueError(f"Ambiguous resolved template: {name}")
                block.rename((name,), mapping[name])
                counts[name] += 1
            if isinstance(value, Block):
                visit(value)
    visit(document)
    if not any(counts.values()):
        raise ValueError("Mission contains no ranked templates")
    document.remove("ecs_templates_rank_tables")
    return counts
