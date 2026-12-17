from starlayer.shacl.types import MutableStarGraphProtocol, StarGraphProtocol


def test_plain_container_does_not_match_protocol() -> None:
    graph = object()

    assert not isinstance(graph, StarGraphProtocol)
    assert not isinstance(graph, MutableStarGraphProtocol)
