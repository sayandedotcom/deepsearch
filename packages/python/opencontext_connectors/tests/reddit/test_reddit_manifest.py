from opencontext_connectors.reddit.manifest import manifest


def test_manifest_exposes_supported_public_tools_only() -> None:
    names = {tool.name for tool in manifest().tools}

    assert {
        "reddit_search_posts",
        "reddit_get_post",
        "reddit_get_posts",
        "reddit_get_comment",
        "reddit_get_post_comments",
        "reddit_get_more_comments",
        "reddit_search_communities",
        "reddit_get_community",
        "reddit_list_community_posts",
        "reddit_get_user",
    }.issubset(names)
    assert "reddit_search_comments" not in names
    assert "reddit_list_user_posts" not in names


def test_manifest_capability_gates_user_history() -> None:
    names = {tool.name for tool in manifest(enable_user_history=True).tools}

    assert {"reddit_list_user_posts", "reddit_list_user_comments"}.issubset(names)
    assert all(tool.input_schema.get("type") == "object" for tool in manifest().tools)
