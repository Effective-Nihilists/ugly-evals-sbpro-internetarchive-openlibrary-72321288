import pytest
from openlibrary.solr.query_utils import (
    EmptyTreeError,
    luqum_parser,
    luqum_remove_child,
    luqum_replace_child,
    luqum_replace_fields,
    luqum_traverse,
)

REMOVE_TESTS = {
    'Complete match': ('title:foo', 'title:foo', ''),
    'Binary Op Left': ('title:foo OR bar:baz', 'bar:baz', 'title:foo'),
    'Binary Op Right': ('title:foo OR bar:baz', 'title:foo', 'bar:baz'),
    'Group': ('(title:foo)', 'title:foo', ''),
    'Unary': ('NOT title:foo', 'title:foo', ''),
}


@pytest.mark.parametrize(
    "query,to_rem,expected", REMOVE_TESTS.values(), ids=REMOVE_TESTS.keys()
)
def test_luqum_remove_child(query: str, to_rem: str, expected: str):
    def fn(query: str, remove: str) -> str:
        q_tree = luqum_parser(query)
        for node, parents in luqum_traverse(q_tree):
            if str(node).strip() == remove:
                try:
                    luqum_remove_child(node, parents)
                except EmptyTreeError:
                    return ''
        return str(q_tree).strip()

    assert fn(query, to_rem) == expected


REPLACE_TESTS = {
    'Complex replace': (
        'title:foo OR id:1',
        'title:foo',
        '(title:foo OR bar:foo)',
        '(title:foo OR bar:foo)OR id:1',
    ),
    'Deeply nested': (
        'title:foo OR (id:1 OR id:2)',
        'id:2',
        '(subject:horror)',
        'title:foo OR (id:1 OR(subject:horror))',
    ),
}


@pytest.mark.parametrize(
    "query,to_rep,rep_with,expected", REPLACE_TESTS.values(), ids=REPLACE_TESTS.keys()
)
def test_luqum_replace_child(query: str, to_rep: str, rep_with: str, expected: str):
    def fn(query: str, to_replace: str, replace_with: str) -> str:
        q_tree = luqum_parser(query)
        for node, parents in luqum_traverse(q_tree):
            if str(node).strip() == to_replace:
                luqum_replace_child(parents[-1], node, luqum_parser(replace_with))
                break
        return str(q_tree).strip()

    assert fn(query, to_rep, rep_with) == expected


def test_luqum_parser():
    def fn(query: str) -> str:
        return str(luqum_parser(query))

    assert fn('title:foo') == 'title:foo'
    assert fn('title:foo bar') == 'title:(foo bar)'
    assert fn('title:foo AND bar') == 'title:(foo AND bar)'
    assert fn('title:foo AND bar AND by:boo') == 'title:(foo AND bar) AND by:boo'
    assert (
        fn('title:foo AND bar AND by:boo blah blah')
        == 'title:(foo AND bar) AND by:(boo blah blah)'
    )
    assert (
        fn('title:foo AND bar AND NOT by:boo') == 'title:(foo AND bar) AND NOT by:boo'
    )
    assert (
        fn('title:(foo bar) AND NOT title:blue') == 'title:(foo bar) AND NOT title:blue'
    )
    assert fn('no fields here!') == 'no fields here!'
    # This is non-ideal
    assert fn('NOT title:foo bar') == 'NOT title:foo bar'


REPLACE_FIELD_TESTS = {
    'Basic work.title': ('work.title:foo', 'title:foo'),
    'Basic work.author': ('work.author:bar', 'author:bar'),
    'Multiple work.prefix': ('work.title:foo AND work.author:bar', 'title:foo AND author:bar'),
    'Nested work.prefix': ('(work.title:foo OR work.subject:horror)', '(title:foo OR subject:horror)'),
    'Non work.field unchanged': ('title:foo', 'title:foo'),
    'Mixed fields': ('work.title:foo AND author:bar', 'title:foo AND author:bar'),
}


@pytest.mark.parametrize(
    "query,expected", REPLACE_FIELD_TESTS.values(), ids=REPLACE_FIELD_TESTS.keys()
)
def test_luqum_replace_fields(query: str, expected: str):
    q_tree = luqum_parser(query)
    result = luqum_replace_fields(q_tree)
    assert str(result).strip() == expected
