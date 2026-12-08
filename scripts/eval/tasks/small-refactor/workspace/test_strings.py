from strings import normalize


def test_normalize() -> None:
    assert normalize(" Foo ") == "foo"
