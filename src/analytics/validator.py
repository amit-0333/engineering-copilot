"""Check SQL written by the model before it runs. This is the second line of defense,
the read only connection in db.py is the first.

Two kinds of rejection:
Blocked: the statement is not a plain SELECT. We stop and never retry.
Invalid: a SELECT that uses something not allowed. The model may try again."""
import sqlglot
from sqlglot import exp
from src.analytics.schema import DICTIONARY

MAX_ROWS = 200
TABLES = set(DICTIONARY)
COLUMNS = {column for _, columns in DICTIONARY.values() for column, _, _ in columns}

# Only these functions may be called. Anything else, such as file readers, is refused.
FUNCTIONS = set("""count count_if countif sum avg min max median mode stddev stddev_samp variance
quantile quantile_cont quantile_disc percentile_cont percentile_disc approx_distinct
round floor ceil abs greatest least coalesce nullif if case cast try_cast
lower upper length trim substring concat concat_ws replace contains starts_with str_position
like ilike regexp_like regexp_matches strftime time_to_str date_trunc timestamp_trunc
date_part extract year month day week quarter dayofweek day_of_week dayname monthname epoch
date_diff datediff timestamp_diff to_days to_hours date date_add date_sub
row_number rank dense_rank lag lead ntile first_value last_value first last
string_agg group_concat list array_agg any_value arg_max arg_min
and or xor exists""".split())


class Blocked(Exception):
    pass


class Invalid(Exception):
    pass


def function_name(node):
    name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
    return name.lower()


def check_sql(sql, max_rows=MAX_ROWS):
    """Return safe SQL to run, rebuilt from the parsed tree without comments."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="duckdb")
                      if s is not None and not isinstance(s, exp.Semicolon)]
    except sqlglot.errors.SqlglotError:
        raise Invalid("The SQL could not be parsed.") from None
    if len(statements) != 1:
        raise Blocked("Exactly one statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, exp.Select):
        raise Blocked("Only a single SELECT statement is allowed (no UNION, no writes).")
    if tree.args.get("into") or tree.args.get("locks"):
        raise Blocked("SELECT INTO and locking clauses are not allowed.")

    # WITH is allowed only at the top, so a name can never mean two different things
    top_with = tree.args.get("with_") or tree.args.get("with")
    if any(w is not top_with for w in tree.find_all(exp.With)):
        raise Invalid("Use WITH only at the start of the query.")
    ctes = top_with.expressions if top_with else []
    if top_with and top_with.args.get("recursive"):
        raise Invalid("Recursive queries are not allowed.")
    cte_names = [c.alias.lower() for c in ctes]
    if set(cte_names) & TABLES:
        raise Invalid("A WITH name cannot be the same as a table name.")

    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier) or table.args.get("db") or table.args.get("catalog"):
            raise Invalid("Use only plain table names.")
        name = table.name.lower()
        # Inside the WITH part, a query may use only the names defined before it
        visible = set(cte_names)
        for position, cte in enumerate(ctes):
            if any(node is table for node in cte.walk()):
                visible = set(cte_names[:position])
        if name not in TABLES | visible:
            raise Invalid(f"Table {name} is not available. Tables: {', '.join(sorted(TABLES))}.")

    for source in list(tree.find_all(exp.From)) + list(tree.find_all(exp.Join)):
        if source.this is not None and not isinstance(source.this, (exp.Table, exp.Subquery)):
            # EXTRACT(year FROM x) is not a From node, so this only catches table functions
            raise Invalid("Only tables and subqueries can follow FROM or JOIN.")
    if tree.find(exp.Lateral) or tree.find(exp.Unnest):
        raise Invalid("LATERAL and UNNEST are not allowed.")

    for node in tree.find_all(exp.Func):
        if function_name(node) not in FUNCTIONS:
            raise Invalid(f"Function {function_name(node)} is not allowed.")

    aliases = {a.alias.lower() for a in tree.find_all(exp.Alias)}
    aliases |= {c.name.lower() for t in tree.find_all(exp.TableAlias) for c in t.columns}
    for column in tree.find_all(exp.Column):
        if isinstance(column.this, exp.Star):
            continue
        if column.name.lower() not in COLUMNS | aliases:
            raise Invalid(f"Column {column.name} does not exist.")

    limit = tree.args.get("limit")
    value = limit.expression if isinstance(limit, exp.Limit) else None
    plain = isinstance(value, exp.Literal) and value.is_int and int(value.this) <= max_rows
    # "LIMIT 100%" looks like a small number but returns every row, so options are not allowed
    if not plain or limit.args.get("limit_options"):
        tree.set("limit", None)
        tree = tree.limit(max_rows)
    return tree.sql(dialect="duckdb", comments=False)